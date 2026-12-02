"""A scripted chat model so graph tests run offline and deterministically."""

from __future__ import annotations

from typing import Any, Callable

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field


def call(name: str, args: dict | None = None, call_id: str | None = None) -> AIMessage:
    """An assistant message that calls one tool."""
    return AIMessage(content="", tool_calls=[{"name": name, "args": args or {},
                                             "id": call_id or f"call_{name}"}])


class ScriptedModel(BaseChatModel):
    """Returns the next scripted reply on each call. A reply may be a callable that
    receives the prompt messages, so a test can respond to tool results."""

    script: list[Any] = Field(default_factory=list)
    seen: list[list[BaseMessage]] = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        self.seen.append(list(messages))
        if not self.script:
            raise AssertionError("ScriptedModel ran out of replies")
        nxt = self.script.pop(0)
        msg: AIMessage = nxt(messages) if isinstance(nxt, Callable) else nxt
        if isinstance(msg, str):
            msg = AIMessage(content=msg)
        return ChatResult(generations=[ChatGeneration(message=msg)])
