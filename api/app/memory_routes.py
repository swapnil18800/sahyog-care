from typing import Annotated, Literal
from uuid import UUID
from fastapi import APIRouter, Depends
from .auth import actor
from .memory_schemas import MemoryUpdate, MemoryDelete, MemoryOut
from .services import chat_memory

router = APIRouter(prefix="/api/v1/chat-memory")
Actor = Annotated[dict, Depends(actor)]
Flow = Literal["doctor", "prescription"]


@router.get("/{flow}/{context}", response_model=MemoryOut)
def read(flow: Flow, context: str, a: Actor):
    return chat_memory.read(a, flow, context)


@router.put("/{flow}/{context}", response_model=MemoryOut)
def update(flow: Flow, context: str, r: MemoryUpdate, a: Actor):
    return chat_memory.update(a, flow, context, r)


@router.delete("/{flow}/{context}", response_model=MemoryOut)
def forget(flow: Flow, context: str, r: MemoryDelete, a: Actor):
    return chat_memory.forget(a, flow, context, r.expected_version)


@router.delete("/{flow}/{context}/turns/{turn_id}", response_model=MemoryOut)
def forget_turn(flow: Flow, context: str, turn_id: UUID, r: MemoryDelete, a: Actor):
    return chat_memory.forget(a, flow, context, r.expected_version, str(turn_id))
