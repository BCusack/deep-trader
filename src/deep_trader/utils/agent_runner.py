from datetime import datetime
from pathlib import Path

from typing import Any

from langchain_core.messages import BaseMessage

from deep_trader.agents.trader_agent import create_trader_agent


def _get_last_message(update: Any) -> BaseMessage | None:
    """Extract the most recent message from a stream update."""

    if hasattr(update, "value") and not isinstance(update, BaseMessage):
        nested = _get_last_message(getattr(update, "value"))
        if nested:
            return nested

    if isinstance(update, dict):
        messages = update.get("messages")
        if hasattr(messages, "value"):
            messages = getattr(messages, "value")
        if isinstance(messages, list) and messages:
            for candidate in reversed(messages):
                if isinstance(candidate, BaseMessage):
                    return candidate
                maybe_message = _get_last_message(candidate)
                if maybe_message:
                    return maybe_message
        value = update.get("value")
        if isinstance(value, BaseMessage):
            return value
        if hasattr(value, "value"):
            maybe_message = _get_last_message(getattr(value, "value"))
            if maybe_message:
                return maybe_message
        if isinstance(value, dict):
            message = value.get("message")
            if isinstance(message, BaseMessage):
                return message
            maybe_message = _get_last_message(message)
            if maybe_message:
                return maybe_message

    if isinstance(update, list):
        for candidate in reversed(update):
            if isinstance(candidate, BaseMessage):
                return candidate
            maybe_message = _get_last_message(candidate)
            if maybe_message:
                return maybe_message

    return None


def _message_to_text(message: BaseMessage | None) -> str:
    """Normalize various message content formats into a printable string."""

    if message is None:
        return ""

    content = getattr(message, "content", "")

    if isinstance(content, str):
        return content

    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                text = block.get("text")
                if text:
                    parts.append(text)
            else:
                text = getattr(block, "text", None)
                if text:
                    parts.append(text)
        return "\n".join(part for part in parts if part)

    blocks = getattr(message, "content_blocks", None)
    if isinstance(blocks, list):
        parts: list[str] = []
        for block in blocks:
            if isinstance(block, dict):
                text = block.get("text")
                if text:
                    parts.append(text)
            else:
                text = getattr(block, "text", None)
                if text:
                    parts.append(text)
        if parts:
            return "\n".join(parts)

    return str(content)


class AgentRunner:
    def __init__(self):
        self.agent = None
        self.outputs_dir = Path(__file__).resolve().parents[2] / "outputs"
        self.outputs_dir.mkdir(exist_ok=True)

    def _ensure_agent(self):
        if self.agent is None:
            self.agent = create_trader_agent()

    def run_agent(self, user_message: str):
        self._ensure_agent()
        if self.agent is None:
            raise RuntimeError("Trader agent failed to initialize.")
        print(f"Running Trader agent with prompt: {user_message}")
        if not user_message:
            raise SystemExit("No prompt provided. Aborting.")

        print("\nAgent Response:\n")
        result = ""
        payload = {"messages": [{"role": "user", "content": user_message}]}

        for chunk in self.agent.stream(payload, stream_mode="updates"):
            for step, data in chunk.items():
                last_message = _get_last_message(data)
                text = _message_to_text(last_message) if last_message else ""
                print(f"step: {step}")
                if text:
                    print(f"content:\n{text}\n")
                else:
                    print("content: (no text)\n")
                if last_message and getattr(last_message, "type", "") == "ai" and not getattr(last_message, "tool_calls", None):
                    result = text

        return result

    def save_report(self, user_message: str, content: str):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = self.outputs_dir / f"trade_plan_{timestamp}.md"
        with output_file.open("w", encoding="utf-8") as file:
            file.write(f"# Crypto Trade Plan\n\n")
            file.write(f"**Prompt:** {user_message}\n\n")
            file.write(content)
        print(f"Report saved to {output_file}")
