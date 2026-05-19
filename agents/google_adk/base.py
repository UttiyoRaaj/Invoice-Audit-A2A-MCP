from typing import Any, Dict

from a2a.types import Message
from google.adk.agents import Agent

from agents.ag2ag import A2AAgent, make_agent_skill, message_to_payload, payload_to_agent_message


class GoogleADKAgent(A2AAgent):
    def __init__(self, name: str, description: str, capabilities: Dict[str, str] = None):
        capabilities = capabilities or {}
        skills = [
            make_agent_skill(
                skill_id=skill_id,
                name=skill_id.replace("_", " ").title(),
                description=skill_description,
                tags=["google-adk", skill_id],
            )
            for skill_id, skill_description in capabilities.items()
        ]
        super().__init__(
            name=name,
            description=description,
            framework="google_adk",
            skills=skills,
        )
        self.adk_agent = Agent(
            name=name,
            description=description,
            instruction=(
                "Execute the declared A2A capabilities for the invoice audit system. "
                "Return structured JSON-compatible results."
            ),
        )

    def handle_message(self, message: Message) -> Message:
        payload = message_to_payload(message)
        result = self.perform_task(payload)
        return payload_to_agent_message(result, context_id=message.context_id, task_id=message.task_id)

    def perform_task(self, payload: Any) -> Any:
        raise NotImplementedError("GoogleADKAgent must implement perform_task")
