import functools
import logging
import os
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional

logger = logging.getLogger("MCP")

_tracer = None
_MCP_TOOLS: Dict[str, "MCPTool"] = {}


def set_tracer(tracer):
    """Set the global tracer instance for tracing tool invocations."""
    global _tracer
    _tracer = tracer


@dataclass(frozen=True)
class MCPTool:
    name: str
    description: str
    func: Callable[..., Any]
    remote_enabled: bool = True


def mcp_tool(
    name: Optional[str] = None,
    description: str = "",
    *,
    remote: bool = True,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Register a plain function as an MCP tool and return its callable facade."""

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        tool_name = name or func.__name__
        tool = MCPTool(
            name=tool_name,
            description=description or (func.__doc__ or "").strip(),
            func=func,
            remote_enabled=remote,
        )
        _MCP_TOOLS[tool_name] = tool
        logger.info("Registered MCP tool: %s", tool_name)

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            if _should_use_remote(tool, args, kwargs):
                try:
                    return _invoke_remote_tool(tool.name, *args, **kwargs)
                except Exception as exc:
                    logger.warning(
                        "Remote MCP invocation failed for %s; falling back local: %s",
                        tool.name,
                        exc,
                    )

            return _invoke_local_tool(tool, *args, **kwargs)

        wrapper.mcp_name = tool.name
        wrapper.mcp_description = tool.description
        wrapper.local = func
        return wrapper

    return decorator


def invoke_mcp_tool(name: str, *args, prefer_remote: bool = True, **kwargs) -> Any:
    """Invoke a registered MCP tool by name for legacy HTTP and diagnostics paths."""
    tool = get_mcp_tool(name)
    if prefer_remote and _should_use_remote(tool, args, kwargs):
        return _invoke_remote_tool(tool.name, *args, **kwargs)
    return _invoke_local_tool(tool, *args, **kwargs)


def get_mcp_tool(name: str) -> MCPTool:
    tool = _MCP_TOOLS.get(name)
    if not tool:
        raise ValueError(f"Tool not found: {name}")
    return tool


def list_mcp_tools():
    return list(_MCP_TOOLS.keys())


def describe_mcp_tools():
    return [
        {
            "name": tool.name,
            "description": tool.description,
        }
        for tool in _MCP_TOOLS.values()
    ]


def iter_mcp_tools():
    return tuple(_MCP_TOOLS.values())


def _invoke_local_tool(tool: MCPTool, *args, **kwargs) -> Any:
    logger.info("Invoking MCP tool locally: %s", tool.name)

    if _tracer and _tracer.enabled:
        with _tracer.trace(f"tool_{tool.name}", {"tool_name": tool.name}):
            return tool.func(*args, **kwargs)

    return tool.func(*args, **kwargs)


def _should_use_remote(tool: MCPTool, args: tuple, kwargs: dict) -> bool:
    if not tool.remote_enabled:
        return False

    if os.getenv("MCP_SERVER_MODE", "").lower() == "server":
        return False

    return bool(os.getenv("MCP_SERVER_URL", "").strip())


def _invoke_remote_tool(name: str, *args, **kwargs) -> Any:
    server_url = os.getenv("MCP_SERVER_URL", "").strip().rstrip("/")
    if not server_url:
        raise RuntimeError("MCP_SERVER_URL is not configured")

    from agents.mcp_sdk import call_remote_tool

    return call_remote_tool(server_url, name, _build_sdk_arguments(*args, **kwargs))


def _build_sdk_arguments(*args, **kwargs) -> Dict[str, Any]:
    if kwargs:
        if args:
            raise ValueError("Remote MCP calls support either positional args or kwargs, not both")
        return kwargs
    if len(args) == 1:
        return {"state": args[0]}
    if not args:
        return {}
    return {f"arg{index}": value for index, value in enumerate(args)}
