"""Factory for the Position Manager subagent."""
from __future__ import annotations

from deepagents import CompiledSubAgent
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model

from deep_trader.utils.agent_config_loader import AgentConfigLoader
from deep_trader.utils.config import get_settings
from deep_trader.utils.langsmith import configure_langsmith_tracing
from deep_trader.utils.mcp import load_bybit_mcp_tools


async def create_position_manager_agent():
    """Build the Position Manager as a compiled subagent with Bybit MCP tools."""

    settings = get_settings()
    configure_langsmith_tracing(settings)

    loader = AgentConfigLoader("agents/position_manager_agent_config.yaml")
    model_name = loader.get_model_name()
    instructions = loader.get_instructions()
    name = loader.get_name()
    description = loader.get_description()
    allowed_tools = loader.get_allowed_bybit_tools()

    tools = await load_bybit_mcp_tools(allowed_tools)
    llm = init_chat_model(model_name)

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
