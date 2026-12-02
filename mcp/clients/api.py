"""HTTP API for a web or mobile front end (e.g. the Sahyog Next.js app).

    uv run uvicorn clients.api:app --port 8000

    POST /chat          {"message": "...", "thread_id": "optional"}   -> Turn
    POST /chat/resume   {"thread_id": "...", "approve": true}         -> Turn
    GET  /health

Every request carries the user's `Authorization: Bearer <token>`; the same token
is forwarded to the MCP servers, which make all access decisions. A Turn with
`pending` set means a write tool is waiting: show its tool and args and call
/chat/resume with the user's choice.

Sessions and checkpoints live in memory. For several workers, use LangGraph's
Postgres checkpointer and keep thread ownership in your database.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import asdict

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from agents.session import HubSession
from common.actors import resolve
from common.llm import LLMConfigError

_sessions: dict[str, HubSession] = {}
_thread_owner: dict[str, str] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    for session in _sessions.values():
        await session.__aexit__(None, None, None)


app = FastAPI(title="Sahyog MCP hub", lifespan=lifespan)


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    thread_id: str | None = Field(default=None, max_length=64)


class ResumeIn(BaseModel):
    thread_id: str = Field(max_length=64)
    approve: bool


async def _session(authorization: str | None) -> HubSession:
    actor = resolve(authorization)
    if actor is None:
        raise HTTPException(401, "invalid token")
    token = authorization.removeprefix("Bearer ").strip()
    if token not in _sessions:
        try:
            _sessions[token] = await HubSession(token, persistent_stdio=False).__aenter__()
        except LLMConfigError as exc:
            raise HTTPException(503, str(exc)) from exc
    return _sessions[token]


def _own(thread_id: str, actor_id: str) -> None:
    owner = _thread_owner.setdefault(thread_id, actor_id)
    if owner != actor_id:  # thread ids are not secrets; never share state across users
        raise HTTPException(403, "thread belongs to another user")


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/chat")
async def chat(body: ChatIn, authorization: str | None = Header(default=None)):
    hub = await _session(authorization)
    if body.thread_id:
        _own(body.thread_id, hub.actor.id)
    turn = await hub.send(body.message, body.thread_id)
    _own(turn.thread_id, hub.actor.id)
    return asdict(turn)


@app.post("/chat/resume")
async def resume(body: ResumeIn, authorization: str | None = Header(default=None)):
    hub = await _session(authorization)
    _own(body.thread_id, hub.actor.id)
    return asdict(await hub.resume(body.thread_id, body.approve))
