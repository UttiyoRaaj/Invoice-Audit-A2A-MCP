from agents.extractor_agent import ExtractorAgent
from agents.mcp import mcp_tool
from agents.observability import emit_trace_event


@mcp_tool(name="DataHarvesterTool", description="Extracts invoice content from documents")
def data_harvester_tool(state: dict) -> dict:
    emit_trace_event("tool.start", {"tool": "DataHarvesterTool", "file": state.get("file_path")})
    extractor = ExtractorAgent()
    result = extractor.run(state)
    emit_trace_event("tool.complete", {"tool": "DataHarvesterTool", "tables": len(result.get("tables", []))})
    return result
