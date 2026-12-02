"""LangGraph supervisor: safety boundary -> router -> one specialist agent per MCP server.

    START -> safety --(emergency / boundary)--> END
                    \\-> router --> booking | records | clinical | knowledge --> END

- `safety` is deterministic code (agents/safety.py); no model call.
- `router` picks one specialist from the servers the signed-in role may use.
  It asks the model for one word instead of forced tool use or structured
  output, which every provider and free model supports.
- Each specialist is a ReAct agent bound only to its server's tools.
- Side-effecting tools pause the graph with `interrupt()` until the user approves.
"""

from __future__ import annotations

import functools
from datetime import datetime

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool
from langchain.agents import create_agent
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.types import interrupt

from agents import safety
from common.db import IST
from config.servers import SERVERS, write_tools


class HubState(MessagesState):
    actor: dict
    route: str
    verdict: str
    router_usage: dict


# ---------------------------------------------------------------- helpers

def text_of(message: BaseMessage) -> str:
    """Plain text of a message whose content may be a string or a list of blocks."""
    content = message.content
    if isinstance(content, str):
        return content
    return "".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")


def compact_history(messages: list[BaseMessage], keep: int = 12) -> list[BaseMessage]:
    """User turns and final assistant replies only. Tool calls from earlier turns belong to
    other specialists' tool sets, and some providers reject unknown tool ids in history."""
    out: list[BaseMessage] = []
    for m in messages:
        if isinstance(m, HumanMessage):
            out.append(m)
        elif isinstance(m, AIMessage) and not m.tool_calls and text_of(m).strip():
            out.append(AIMessage(content=text_of(m)))
    return out[-keep:]


def approved(decision) -> bool:
    if isinstance(decision, dict):
        decision = decision.get("decision")
    return decision is True or str(decision).strip().lower() in {"approve", "approved", "yes", "y"}


def with_approval(tool: BaseTool) -> BaseTool:
    """Pause before a side-effecting tool runs. The interrupt payload is what the UI shows."""
    original = tool.coroutine

    @functools.wraps(original)
    async def gated(runtime=None, **arguments):
        decision = interrupt({"type": "approval", "tool": tool.name, "args": arguments})
        if not approved(decision):
            note = "The user declined this action, so nothing was changed. Do not retry unless asked."
            return (note, None) if tool.response_format == "content_and_artifact" else note
        return await original(runtime=runtime, **arguments)

    return tool.model_copy(update={"coroutine": gated})


def specialist_prompt(server: str, actor: dict) -> str:
    who = f"{actor['name']} (role: {actor['role']}"
    who += f", patient id {actor['patient_id']})" if actor.get("patient_id") else ")"
    today = datetime.now(IST).strftime("%A %d %B %Y, %H:%M IST")
    return f"""You are the {server} assistant in Sahyog Care, a clinic network in Pune and Hyderabad.
You are helping {who}. Now: {today}.
Your area: {SERVERS[server]['domain']}

Rules:
- Use your tools for every fact about doctors, slots, appointments and records. Never invent ids, names, times or results.
- Chain tools when needed, e.g. search_doctors -> list_slots -> book_slot.
- When the user clearly asks to book, cancel or save something, call the tool. The app asks the user to confirm before it runs, so do not ask for confirmation in text first.
- For records, answer only from returned quotes and cite them as (document_id, page X).
- Never diagnose, interpret results as good or bad, or advise on medicines or doses. Suggest asking the doctor.
- If a tool returns an error, explain it plainly. If the request is outside your area, say what you can help with.
- Reply briefly in plain language. Show times in IST like "Tue 3 Dec, 10:00"."""


ROUTER_PROMPT = """Route the user's latest message to exactly one assistant.

{options}

Reply with only the assistant name, one word, nothing else."""


# ---------------------------------------------------------------- graph

def build_graph(
    *,
    tools_by_server: dict[str, list[BaseTool]],
    model: BaseChatModel,
    router_model: BaseChatModel | None = None,
    checkpointer=None,
):
    router_model = router_model or model
    gated = write_tools()
    specialists = {}
    for server, tools in tools_by_server.items():
        tools = [with_approval(t) if t.name in gated else t for t in tools]
        specialists[server] = tools

    def safety_node(state: HubState):
        last = next(m for m in reversed(state["messages"]) if isinstance(m, HumanMessage))
        verdict = safety.check(text_of(last), state["actor"]["role"])
        if verdict.kind == "ok":
            return {"verdict": "ok"}
        return {"verdict": verdict.kind, "route": "",
                "messages": [AIMessage(content=verdict.reply, name="safety")]}

    async def router_node(state: HubState):
        options = list(tools_by_server)
        if len(options) == 1:
            return {"route": options[0], "router_usage": {}}
        lines = "\n".join(f"- {n}: {SERVERS[n]['domain']}" for n in options)
        prompt = [SystemMessage(content=ROUTER_PROMPT.format(options=lines)),
                  *compact_history(state["messages"], keep=5)]
        reply = await router_model.ainvoke(prompt)
        answer = text_of(reply).strip().lower()
        # First option named in the reply wins; fall back to the role's first server.
        hits = sorted((answer.find(n), n) for n in options if n in answer)
        route = hits[0][1] if hits else options[0]
        return {"route": route, "router_usage": dict(getattr(reply, "usage_metadata", None) or {})}

    def make_specialist(server: str):
        async def node(state: HubState, config):
            agent = create_agent(
                model, specialists[server],
                system_prompt=specialist_prompt(server, state["actor"]), name=server,
            )
            history = compact_history(state["messages"])
            result = await agent.ainvoke({"messages": history}, config)
            return {"messages": result["messages"][len(history):]}
        return node

    g = StateGraph(HubState)
    g.add_node("safety", safety_node)
    g.add_node("router", router_node)
    for server in specialists:
        g.add_node(server, make_specialist(server))
        g.add_edge(server, END)
    g.add_edge(START, "safety")
    g.add_conditional_edges("safety", lambda s: "router" if s["verdict"] == "ok" else END,
                            ["router", END])
    g.add_conditional_edges("router", lambda s: s["route"], list(specialists))
    return g.compile(checkpointer=checkpointer)


def tools_called(messages: list[BaseMessage]) -> list[str]:
    return [c["name"] for m in messages if isinstance(m, AIMessage) for c in m.tool_calls]


def tool_errors(messages: list[BaseMessage]) -> list[str]:
    return [text_of(m) for m in messages if isinstance(m, ToolMessage) and '"error"' in text_of(m)]
