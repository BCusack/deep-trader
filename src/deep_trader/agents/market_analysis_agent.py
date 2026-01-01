"""Factory for the Market Analysis subagent."""
from __future__ import annotations

from deepagents import CompiledSubAgent
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain_core.tools import Tool

from deep_trader.tools.search_tool import internet_search
from deep_trader.utils.agent_config_loader import AgentConfigLoader
from deep_trader.utils.config import get_settings
from deep_trader.utils.langsmith import configure_langsmith_tracing
from deep_trader.utils.mcp import load_bybit_mcp_tools


def create_market_analysis_agent():
    """Build the Market Analysis subagent as a compiled subagent."""

    settings = get_settings()
    configure_langsmith_tracing(settings)

    loader = AgentConfigLoader("agents/market_analysis_agent_config.yaml")
    model_name = loader.get_model_name()
    instructions = loader.get_instructions()
    name = loader.get_name()
    description = loader.get_description()
    allowed_mcp_tools = loader.get_allowed_bybit_tools()

    llm = init_chat_model(model_name)
    mcp_tools = load_bybit_mcp_tools(allowed_mcp_tools)
    tools = [
        Tool(
            name="internet_search",
            description="Run a Tavily search for market data and catalysts.",
            func=internet_search,
        ),
    ]
    tools.extend(mcp_tools)

    agent_app = create_agent(
        model=llm,
        tools=tools,
        system_prompt=instructions,
    )
    return CompiledSubAgent(
        name=name,
        description=description,
        runnable=agent_app,
    )
