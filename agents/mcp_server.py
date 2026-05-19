"""ASGI entrypoint for the official SDK-style MCP server."""

from __future__ import annotations

import contextlib

from dotenv import load_dotenv
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route

from agents.mcp import describe_mcp_tools, invoke_mcp_tool, iter_mcp_tools
from agents.mcp_sdk import SERVER_NAME, create_mcp_server


load_dotenv()

mcp = create_mcp_server()


async def health(request: Request) -> JSONResponse:
    return JSONResponse(
        {
            "status": "ok",
            "server": SERVER_NAME,
            "mcp_endpoint": "/mcp",
            "tools": [tool.name for tool in iter_mcp_tools() if tool.remote_enabled],
        }
    )


async def list_tools(request: Request) -> JSONResponse:
    remote_tool_names = {tool.name for tool in iter_mcp_tools() if tool.remote_enabled}
    return JSONResponse(
        {
            "tools": [
                tool
                for tool in describe_mcp_tools()
                if tool["name"] in remote_tool_names
            ]
        }
    )


async def call_tool(request: Request) -> JSONResponse:
    tool_name = request.path_params["tool_name"]
    payload = await request.json()
    try:
        result = invoke_mcp_tool(
            tool_name,
            *payload.get("args", []),
            prefer_remote=False,
            **payload.get("kwargs", {}),
        )
        return JSONResponse(result)
    except Exception as exc:
        return JSONResponse({"detail": str(exc)}, status_code=500)


@contextlib.asynccontextmanager
async def lifespan(app: Starlette):
    async with mcp.session_manager.run():
        yield


app = Starlette(
    routes=[
        Route("/health", health, methods=["GET"]),
        Route("/mcp/tools", list_tools, methods=["GET"]),
        Route("/mcp/tools/{tool_name}/call", call_tool, methods=["POST"]),
        Mount("/mcp", app=mcp.streamable_http_app()),
    ],
    lifespan=lifespan,
)
