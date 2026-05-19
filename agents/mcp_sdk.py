"""MCP SDK server/client bridge for @mcp_tool functions."""

from __future__ import annotations

import asyncio
import json
from typing import Any, Dict

from agents.bootstrap import register_agentic_components
from agents.mcp import iter_mcp_tools

try:
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client
    from mcp.server.fastmcp import FastMCP
except ImportError as exc:  # pragma: no cover - exercised only before deps are installed
    raise RuntimeError(
        "The official MCP SDK is required. Install dependencies with "
        "`pip install -r requirements.txt`."
    ) from exc


SERVER_NAME = "invoice-auditor-mcp"


def create_mcp_server(streamable_http_path: str = "/") -> FastMCP:
    """Create an MCP server from functions registered with @mcp_tool."""

    register_agentic_components(include_watcher_agent=False, include_rag_agent=False)

    mcp = FastMCP(
        SERVER_NAME,
        instructions=(
            "Invoice auditing tools for extracting, translating, validating, "
            "and reporting on invoice documents."
        ),
        stateless_http=True,
        json_response=True,
        streamable_http_path=streamable_http_path,
    )

    for tool in iter_mcp_tools():
        if not tool.remote_enabled:
            continue
        mcp.tool(
            name=tool.name,
            description=tool.description,
            structured_output=False,
        )(tool.func)

    return mcp


def normalize_mcp_url(server_url: str) -> str:
    """Accept either a base server URL or the concrete /mcp endpoint."""
    url = server_url.strip().rstrip("/")
    if not url:
        raise RuntimeError("MCP_SERVER_URL is not configured")
    if not url.endswith("/mcp"):
        url = f"{url}/mcp"
    return url


def call_remote_tool(server_url: str, name: str, arguments: Dict[str, Any]) -> Any:
    """Call an SDK MCP tool from synchronous application code."""
    return asyncio.run(_call_remote_tool_async(normalize_mcp_url(server_url), name, arguments))


async def _call_remote_tool_async(mcp_url: str, name: str, arguments: Dict[str, Any]) -> Any:
    async with streamable_http_client(mcp_url) as (read_stream, write_stream, _):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            result = await session.call_tool(name, arguments=arguments)
            return _decode_call_result(result)


def _decode_call_result(result: Any) -> Any:
    structured = getattr(result, "structuredContent", None)
    if structured is None:
        structured = getattr(result, "structured_content", None)
    if structured is not None:
        return structured

    content = getattr(result, "content", None) or []
    if not content:
        return None

    first = content[0]
    text = getattr(first, "text", None)
    if text is None:
        return first

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def main() -> None:
    create_mcp_server(streamable_http_path="/mcp").run(transport="streamable-http")


if __name__ == "__main__":
    main()
