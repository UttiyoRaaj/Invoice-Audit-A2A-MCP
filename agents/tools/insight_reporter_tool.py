from agents.mcp import mcp_tool
from agents.observability import emit_trace_event
from agents.rai_guardrails import RAIGuardrail
from agents.reporting_agent import ReportingAgent


_guardrail = RAIGuardrail()


@mcp_tool(name="InsightReporterTool", description="Generates audit reports and recommendations")
def insight_reporter_tool(state: dict) -> dict:
    invoice_number = state.get("structured_data", {}).get("invoice_number")
    emit_trace_event("tool.start", {"tool": "InsightReporterTool", "invoice_number": invoice_number})
    reporter = ReportingAgent()
    result = reporter.run(state)

    prompt = f"Generate an audit summary for invoice {state.get('file_path', 'unknown')}"
    output = str(result.get("audit_summary", {}))
    _guardrail.enforce(prompt, output)
    emit_trace_event("tool.complete", {"tool": "InsightReporterTool", "status": result.get("validation_report", {}).get("status")})

    return result
