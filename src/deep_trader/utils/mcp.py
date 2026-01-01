"""Utilities for constructing MCP toolsets used by agents."""

import asyncio
import atexit
import os
from typing import Any, Dict, Iterable, List, Optional

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from langchain_mcp_adapters.tools import load_mcp_tools
from deep_trader.utils.config import get_settings


def build_bybit_env() -> Dict[str, str]:
    """Build environment variables for the Bybit MCP server.

    Pulls API keys from settings if available; otherwise relies on process env.
    """
    settings = get_settings()
    env = dict(os.environ)  # inherit current env

    if settings.bybit_api_key:
        env.setdefault("BYBIT_API_KEY", settings.bybit_api_key)
    if settings.bybit_api_secret:
        env.setdefault("BYBIT_API_SECRET", settings.bybit_api_secret)

    return env


bybit_mcp = StdioServerParameters(
    command="uvx",
    args=["bybit-mcp"],
    env=build_bybit_env(),
)

_stdio_context = None
_session_context = None
_session: ClientSession | None = None


async def load_bybit_mcp_tools(allowed_names: Optional[Iterable[str]] = None) -> List[Any]:
    """Load LangChain tools from the Bybit MCP server via stdio.

    Returns a list of langchain_core.tools.BaseTool-compatible objects.
    If adapters or MCP SDK are not available, returns an empty list.
    """

    try:
        session = await _ensure_session()
        if session is None:
            return []
        tools = await load_mcp_tools(session)
        if allowed_names:
            allowed = {name for name in allowed_names}
            tools = [t for t in tools if getattr(t, "name", None) in allowed]
        return tools
    except Exception:
        return []


async def _ensure_session() -> ClientSession | None:
    """Ensure we have an active MCP session to reuse across tool calls."""

    global _stdio_context, _session_context, _session

    if _session is not None:
        return _session

    try:
        _stdio_context = stdio_client(bybit_mcp)
        read, write = await _stdio_context.__aenter__()
        _session_context = ClientSession(read, write)
        _session = await _session_context.__aenter__()
        await _session.initialize()
        return _session
    except Exception:
        await _close_session()
        return None


async def _close_session() -> None:
    """Close any open MCP session. Safe to call multiple times."""

    global _stdio_context, _session_context, _session

    if _session is not None:
        try:
            await _session.__aexit__(None, None, None)
        except Exception:
            pass
        _session = None

    if _session_context is not None:
        _session_context = None

    if _stdio_context is not None:
        try:
            await _stdio_context.__aexit__(None, None, None)
        except Exception:
            pass
        _stdio_context = None


async def close_bybit_mcp_session() -> None:
    """Public helper to release the Bybit MCP session before shutdown."""

    await _close_session()


def _shutdown_session() -> None:
    """Synchronous shutdown hook for process exit."""

    try:
        asyncio.run(_close_session())
    except RuntimeError:
        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(_close_session())
        finally:
            loop.close()


atexit.register(_shutdown_session)
