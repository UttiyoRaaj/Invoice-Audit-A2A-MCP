from agents.mcp import mcp_tool
from agents.observability import emit_trace_event
from agents.rai_guardrails import RAIGuardrail
from agents.translation_agent import TranslatorAgent


_guardrail = RAIGuardrail()


@mcp_tool(name="LangBridgeTool", description="Translates invoice content to English")
def lang_bridge_tool(state: dict) -> dict:
    emit_trace_event("tool.start", {"tool": "LangBridgeTool", "file": state.get("file_path")})
    translator = TranslatorAgent()
    raw_text = state.get("raw_text", "")
    state = translator.run(state)

    prompt = f"Translate invoice text into English: {raw_text[:2000]}"
    output = state.get("translated_text", "")
    _guardrail.enforce(prompt, output)
    emit_trace_event("tool.complete", {"tool": "LangBridgeTool", "confidence": state.get("translation_confidence")})
    return state
