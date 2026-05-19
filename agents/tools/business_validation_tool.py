from agents.ag2ag import a2a_client
from agents.mcp import mcp_tool
from agents.observability import emit_trace_event
from agents.rai_guardrails import RAIGuardrail


_guardrail = RAIGuardrail()


@mcp_tool(name="BusinessValidationTool", description="Validates invoice data against enterprise ERP systems")
def business_validation_tool(state: dict) -> dict:
    invoice_number = state.get("structured_data", {}).get("invoice_number")
    emit_trace_event("tool.start", {"tool": "BusinessValidationTool", "invoice_number": invoice_number})
    response = a2a_client.invoke(
        receiver="BusinessValidationAgent",
        payload=state,
        sender="BusinessValidationTool",
    )

    prompt = f"Cross-validate invoice against ERP data for {state.get('file_path', 'unknown')}"
    output = str(response.get("business_validation", {}))
    _guardrail.enforce(prompt, output)

    state["business_validation"] = response.get("business_validation", {})
    emit_trace_event("tool.complete", {"tool": "BusinessValidationTool", "status": state["business_validation"].get("status")})
    return state
