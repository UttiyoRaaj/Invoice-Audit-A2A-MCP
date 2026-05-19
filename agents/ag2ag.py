import json
import logging
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentProvider,
    AgentSkill,
    Message,
    Part,
    DataPart,
    Role,
    TextPart
)

try:
    from a2a.utils.message import new_agent_parts_message
except ImportError:
    def new_agent_parts_message(
        parts: list[Part],
        context_id: Optional[str] = None,
        task_id: Optional[str] = None,
    ) -> Message:
        return Message(
            messageId=str(uuid.uuid4()),
            role=Role.agent,
            parts=parts,
            contextId=context_id,
            taskId=task_id,
        )

try:
    from agents.observability import emit_trace_event
except ModuleNotFoundError:
    project_root = Path(__file__).resolve().parents[1]
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    from agents.observability import emit_trace_event

logger = logging.getLogger("A2A")

DEFAULT_A2A_BASE_URL = "http://localhost:9000/a2a"
DEFAULT_INPUT_MODES = ["application/json", "text/plain"]
DEFAULT_OUTPUT_MODES = ["application/json", "text/plain"]


class A2AAgent:
    """Base adapter for agents exposed through A2A SDK cards and messages."""

    def __init__(
        self,
        *,
        name: str,
        description: str,
        framework: str,
        skills: Iterable[AgentSkill],
        url: Optional[str] = None,
        version: str = "1.0.0",
    ):
        self.name = name
        self.framework = framework
        self.agent_card = AgentCard(
            name=name,
            description=description,
            url=url or f"{DEFAULT_A2A_BASE_URL}/{name}",
            version=version,
            provider=AgentProvider(organization="Invoice Audit LTRP", url="http://localhost"),
            capabilities=AgentCapabilities(
                streaming=False,
                pushNotifications=False,
                stateTransitionHistory=False,
            ),
            skills=list(skills),
            defaultInputModes=DEFAULT_INPUT_MODES,
            defaultOutputModes=DEFAULT_OUTPUT_MODES,
            preferredTransport="JSONRPC",
        )

    @property
    def capabilities(self) -> Dict[str, str]:
        return {skill.id: skill.description for skill in self.agent_card.skills}

    def handle_message(self, message: Message) -> Message:
        raise NotImplementedError("A2AAgent must implement handle_message()")


class FunctionA2AAgent(A2AAgent):
    """A2A adapter for framework-owned callables such as a LangGraph pipeline."""

    def __init__(
        self,
        *,
        name: str,
        description: str,
        framework: str,
        skills: Iterable[AgentSkill],
        handler,
        url: Optional[str] = None,
        version: str = "1.0.0",
    ):
        super().__init__(
            name=name,
            description=description,
            framework=framework,
            skills=skills,
            url=url,
            version=version,
        )
        self.handler = handler

    def handle_message(self, message: Message) -> Message:
        payload = message_to_payload(message)
        result = self.handler(payload)
        return payload_to_agent_message(result, context_id=message.context_id, task_id=message.task_id)


class LocalA2AClient:
    """In-process A2A client/directory using SDK AgentCards and Messages."""

    def __init__(self):
        self._agents: Dict[str, A2AAgent] = {}

    def register(self, agent: A2AAgent) -> None:
        self._agents[agent.name] = agent
        logger.info("Registered A2A agent card: %s [%s]", agent.name, agent.framework)

    def get_agent_card(self, name: str) -> AgentCard:
        agent = self._agents.get(name)
        if not agent:
            raise ValueError(f"Agent not registered: {name}")
        return agent.agent_card

    def discover_agent_cards(self) -> Dict[str, AgentCard]:
        return {name: agent.agent_card for name, agent in self._agents.items()}

    def agent_framework(self, name: str) -> str:
        agent = self._agents.get(name)
        if not agent:
            raise ValueError(f"Agent not registered: {name}")
        return agent.framework

    def invoke(
        self,
        receiver: str,
        payload: Any,
        *,
        sender: str = "LangGraphOrchestrator",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Any:
        agent = self._agents.get(receiver)
        if not agent:
            raise ValueError(f"Agent not registered: {receiver}")

        message = payload_to_user_message(payload, sender=sender, metadata=metadata)
        logger.info("A2A message from %s to %s", sender, receiver)
        emit_trace_event("a2a.message.sent", {"sender": sender, "receiver": receiver, "metadata": metadata or {}})

        response = agent.handle_message(message)

        emit_trace_event("a2a.message.received", {"receiver": receiver, "sender": sender})
        return message_to_payload(response)


def make_agent_skill(
    *,
    skill_id: str,
    name: str,
    description: str,
    tags: Optional[list[str]] = None,
    examples: Optional[list[str]] = None,
) -> AgentSkill:
    return AgentSkill(
        id=skill_id,
        name=name,
        description=description,
        tags=tags or [],
        examples=examples,
        inputModes=DEFAULT_INPUT_MODES,
        outputModes=DEFAULT_OUTPUT_MODES,
    )


def payload_to_user_message(
    payload: Any,
    *,
    sender: str,
    metadata: Optional[Dict[str, Any]] = None,
) -> Message:
    return Message(
        messageId=str(uuid.uuid4()),
        role=Role.user,
        parts=[_payload_part(payload)],
        metadata={
            "sender": sender,
            **(metadata or {}),
        },
    )


def payload_to_agent_message(payload: Any, context_id: Optional[str] = None, task_id: Optional[str] = None) -> Message:
    return new_agent_parts_message(
        [_payload_part(payload)],
        context_id=context_id,
        task_id=task_id,
    )


def _payload_part(payload: Any) -> Part:
    if DataPart is not None:
        return Part(root=DataPart(data={"payload": payload}))

    return Part(root=TextPart(text=json.dumps({"payload": payload}, default=str)))


def message_to_payload(message: Message) -> Any:
    if not message.parts:
        return None

    first_part = message.parts[0].root
    if DataPart is not None and isinstance(first_part, DataPart):
        if set(first_part.data.keys()) == {"payload"}:
            return first_part.data["payload"]
        return first_part.data

    part_data = getattr(first_part, "data", None)
    if isinstance(part_data, dict):
        if set(part_data.keys()) == {"payload"}:
            return part_data["payload"]
        return part_data

    if isinstance(first_part, TextPart):
        try:
            text_payload = json.loads(first_part.text)
            if isinstance(text_payload, dict) and set(text_payload.keys()) == {"payload"}:
                return text_payload["payload"]
            return text_payload
        except json.JSONDecodeError:
            return first_part.text

    return first_part


def agent_cards_as_dict() -> Dict[str, Dict[str, Any]]:
    return {
        name: card.model_dump(by_alias=True, exclude_none=True)
        for name, card in a2a_client.discover_agent_cards().items()
    }


def agent_discovery_as_dict() -> Dict[str, Dict[str, Any]]:
    return {
        name: {
            "framework": a2a_client.agent_framework(name),
            "agent_card": card.model_dump(by_alias=True, exclude_none=True),
        }
        for name, card in a2a_client.discover_agent_cards().items()
    }


a2a_client = LocalA2AClient()
