"""One signed-in user's connection to the hub: MCP clients + compiled graph + turns.

    async with HubSession("demo-arjun") as hub:
        turn = await hub.send("Book me a cardiologist in Pune", thread_id="t1")
        if turn.pending:                      # a write tool is waiting for approval
            turn = await hub.resume("t1", approve=True)
        print(turn.reply)

HTTP servers are called statelessly with the user's bearer token. By default the
stdio knowledge server is kept open as one persistent session, so it is not
respawned for every call (see `persistent_stdio`).
"""

from __future__ import annotations

import time
import uuid
from contextlib import AsyncExitStack
from dataclasses import dataclass, field

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from agents.graph import build_graph, text_of, tool_errors, tools_called
from common.actors import resolve
from common.llm import build_chat_model
from config.servers import SERVERS, connections, servers_for_role


@dataclass
class Turn:
    thread_id: str
    reply: str = ""
    pending: dict | None = None  # {"type": "approval", "tool": ..., "args": {...}}
    route: str = ""
    verdict: str = "ok"
    tools: list[str] = field(default_factory=list)
    tool_errors: list[str] = field(default_factory=list)
    usage: dict = field(default_factory=dict)
    seconds: float = 0.0


class HubSession:
    def __init__(
        self,
        token: str,
        *,
        model: BaseChatModel | None = None,
        router_model: BaseChatModel | None = None,
        checkpointer=None,
        persistent_stdio: bool = True,
    ):
        # Keep stdio servers open for the session (fast) when one task owns the session,
        # as in the CLI. A web server touches the session from many request tasks, and
        # anyio requires the task that opened a stdio session to close it, so it uses a
        # fresh stdio process per call instead.
        self.persistent_stdio = persistent_stdio
        self.token = token
        self.actor = resolve(token)
        if self.actor is None:
            raise PermissionError("Unknown token")
        self._model = model
        self._router_model = router_model
        self._checkpointer = checkpointer or InMemorySaver()
        self._stack = AsyncExitStack()
        self.graph = None
        self.tools_by_server: dict = {}

    async def __aenter__(self):
        names = servers_for_role(self.actor.role)
        client = MultiServerMCPClient(connections(self.token, names))
        for name in names:
            if SERVERS[name]["transport"] == "stdio" and self.persistent_stdio:
                session = await self._stack.enter_async_context(client.session(name))
                self.tools_by_server[name] = await load_mcp_tools(session)
            else:
                self.tools_by_server[name] = await client.get_tools(server_name=name)
        model = self._model or build_chat_model(role="agent")
        router = self._router_model or (self._model and model) or build_chat_model(role="router")
        self.graph = build_graph(tools_by_server=self.tools_by_server, model=model,
                                 router_model=router, checkpointer=self._checkpointer)
        return self

    async def __aexit__(self, *exc):
        await self._stack.aclose()

    # ------------------------------------------------------------ turns

    def _config(self, thread_id: str) -> dict:
        return {"configurable": {"thread_id": thread_id}, "recursion_limit": 25}

    async def _run(self, payload, thread_id: str) -> Turn:
        config = self._config(thread_id)
        before = await self.graph.aget_state(config)
        start_len = len(before.values.get("messages", [])) if before.values else 0
        started = time.perf_counter()
        result = await self.graph.ainvoke(payload, config)
        elapsed = time.perf_counter() - started

        state = await self.graph.aget_state(config)
        messages = state.values.get("messages", [])
        new = messages[start_len:]
        turn = Turn(thread_id=thread_id, route=state.values.get("route", ""),
                    verdict=state.values.get("verdict", "ok"), seconds=round(elapsed, 2))
        turn.tools = tools_called(new)
        turn.tool_errors = tool_errors(new)
        usage = {"input_tokens": 0, "output_tokens": 0}
        for m in new:
            for k in usage:
                usage[k] += (getattr(m, "usage_metadata", None) or {}).get(k, 0)
        if not isinstance(payload, Command):  # the router ran on this call, not on a resume
            for k in usage:
                usage[k] += state.values.get("router_usage", {}).get(k, 0)
        turn.usage = usage

        interrupts = result.get("__interrupt__") if isinstance(result, dict) else None
        if interrupts:
            turn.pending = interrupts[0].value
        else:
            last = next((m for m in reversed(new) if isinstance(m, AIMessage)), None)
            turn.reply = text_of(last).strip() if last else ""
        return turn

    async def send(self, text: str, thread_id: str | None = None) -> Turn:
        thread_id = thread_id or uuid.uuid4().hex[:12]
        payload = {"messages": [HumanMessage(content=text)], "actor": self.actor.to_dict()}
        return await self._run(payload, thread_id)

    async def resume(self, thread_id: str, approve: bool) -> Turn:
        decision = {"decision": "approve" if approve else "decline"}
        return await self._run(Command(resume=decision), thread_id)
