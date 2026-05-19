from pathlib import Path
from typing import Callable

from agents.ag2ag import a2a_client
from agents.mcp import mcp_tool
from agents.observability import emit_trace_event


@mcp_tool(name="InvoiceWatcherTool", description="Monitors invoices on file system", remote=False)
def invoice_watcher_tool(incoming_dir: str, callback: Callable):
    incoming_path = Path(incoming_dir)
    incoming_path.mkdir(parents=True, exist_ok=True)

    emit_trace_event("tool.start", {"tool": "InvoiceWatcherTool", "incoming_dir": str(incoming_path)})

    response = a2a_client.invoke(
        receiver="InvoiceWatcherAgent",
        payload={"incoming_dir": incoming_path, "callback": callback},
        sender="InvoiceWatcherTool",
    )

    emit_trace_event("tool.complete", {"tool": "InvoiceWatcherTool", "status": response.get("status")})
    return response
