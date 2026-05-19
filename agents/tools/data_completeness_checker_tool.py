from agents.invoice_validation_agent import InvoiceValidationAgent, load_rules
from agents.mcp import mcp_tool
from agents.observability import emit_trace_event
from agents.rai_guardrails import RAIGuardrail


_rules = load_rules()
_guardrail = RAIGuardrail()


@mcp_tool(
    name="DataCompletenessCheckerTool",
    description="Validates extracted invoice fields and data completeness",
)
def data_completeness_checker_tool(state: dict) -> dict:
    invoice_number = state.get("structured_data", {}).get("invoice_number")
    emit_trace_event("tool.start", {"tool": "DataCompletenessCheckerTool", "invoice_number": invoice_number})
    validator = InvoiceValidationAgent(_rules)
    structured_data = state.get("structured_data", {})
    invoice_report = validator.validate(structured_data)

    prompt = f"Validate invoice data completeness for {structured_data.get('invoice_number', 'unknown')}"
    output = str(invoice_report)
    _guardrail.enforce(prompt, output)

    state["invoice_validation"] = invoice_report
    emit_trace_event("tool.complete", {"tool": "DataCompletenessCheckerTool", "status": invoice_report.get("status")})
    return state
