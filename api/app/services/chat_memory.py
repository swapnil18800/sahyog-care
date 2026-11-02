"""Consented operational memory, never clinical truth or an authorization source.

Store at most twelve user questions plus validated topic metadata. Reconstruct
answers from current authorised services; never replay stale clinical snapshots.
"""

from ..telemetry import traced
import hashlib
import json
from contextlib import contextmanager
from datetime import date, datetime, timezone
from types import SimpleNamespace
from psycopg.types.json import Jsonb
from fastapi import HTTPException
from ..db import transaction
from ..errors import deny
from .core import audit


@contextmanager
def scoped(actor):
    with transaction() as db:
        db.execute("select set_config('care.memory_actor',%s,true)", (actor["id"],))
        yield db


def role(actor, flow):
    if (
        (flow == "doctor" and actor["role"] != "doctor")
        or (flow == "prescription" and actor["role"] != "patient")
        or flow not in {"doctor", "prescription"}
    ):
        deny("CHAT_MEMORY_ACCESS_DENIED")


def signature(pages):
    return hashlib.sha256(
        json.dumps(pages, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


@traced("memory.authorize_source")
def source(actor, flow, context):
    role(actor, flow)
    if flow == "doctor":
        from .doctor_brief import _doctor

        _doctor(actor)
        try:
            if date.fromisoformat(context).isoformat() != context:
                raise ValueError()
        except ValueError:
            deny("CHAT_MEMORY_CONTEXT_INVALID", 422)
        return None
    from . import records

    return records.pages(actor, context)


def fetch(db, actor, flow, context, lock=False):
    return db.execute(
        "select *,expires_at>clock_timestamp() as active from care.chat_memories where actor_id=%s and flow=%s and context_key=%s"
        + (" for update" if lock else ""),
        (actor["id"], flow, context),
    ).fetchone()


def metadata(row=None):
    if not row or not row.get("active", True):
        return {
            "enabled": False,
            "version": 0,
            "expires_at": None,
            "text_size": "standard",
            "turns": [],
            "episodes": [],
        }
    labels = {
        "brief": "Day overview",
        "appointments": "Assigned appointments",
        "patients": "Recorded patient mix",
        "busiest": "Busiest booked hours",
        "articles": "Specialty reading",
        "surgery": "Surgery data status",
        "general_education": "General medicine information",
        "prescription_fact": "Prescription facts",
        "clarification": "Medicine clarification",
        "handoff": "Question for a clinician",
    }
    return {
        "enabled": True,
        "version": row["version"],
        "expires_at": row["expires_at"],
        "text_size": row["text_size"],
        "turns": [],
        "episodes": [
            {
                "id": t["id"],
                "at": t["at"],
                "label": labels.get(t["topic"], "Prescription discussion")
                + (" · " + t["medicine_name"] if t.get("medicine_name") else "")
                + (" · " + t["date"] if t.get("date") else ""),
            }
            for t in row["turns"]
        ],
    }


def project(actor, flow, context, row, pages=None):
    out = metadata(row)
    if not out["enabled"]:
        return out
    if flow == "prescription":
        from . import prescription_chat

        history = []
        for turn in row["turns"]:
            reply = prescription_chat.answer(
                context,
                turn["question"],
                pages,
                [] if turn.get("medicine_name") else history[-3:],
                turn.get("medicine_name"),
            )
            out["turns"].append(
                {"id": turn["id"], "question": turn["question"], "response": reply}
            )
            history.append(SimpleNamespace(question=turn["question"]))
    else:
        from . import doctor_brief

        for turn in row["turns"]:
            reply = doctor_brief.answer(
                actor,
                turn["question"],
                date.fromisoformat(turn["date"]),
                previous_intent=turn["topic"],
                resolved_date=True,
            )
            out["turns"].append(
                {"id": turn["id"], "question": turn["question"], "response": reply}
            )
    return out


@traced("memory.read")
def read(actor, flow, context):
    try:
        pages = source(actor, flow, context)
    except HTTPException as exc:
        if flow != "prescription" or exc.status_code != 409:
            raise
        # Source checks can close after consent. Return only control metadata,
        # never saved content, so the verified owner can still erase it.
        from . import records

        records.document(actor, context)
        with scoped(actor) as db:
            row = fetch(db, actor, flow, context)
        out = metadata(row)
        out["episodes"] = []
        out["source_unavailable"] = True
        audit(actor, "chat_memory_read", None)
        return out
    changed = False
    with scoped(actor) as db:
        row = fetch(db, actor, flow, context, True)
        if row and not row["active"]:
            db.execute("delete from care.chat_memories where id=%s", (row["id"],))
            row = None
        if row and pages is not None and row["source_signature"] != signature(pages):
            row = db.execute(
                "update care.chat_memories set turns='[]',source_signature=%s,version=version+1 where id=%s returning *,true as active",
                (signature(pages), row["id"]),
            ).fetchone()
            changed = True
    out = project(actor, flow, context, row, pages)
    out["source_changed"] = changed
    audit(actor, "chat_memory_read", None)
    return out


@traced("memory.update_consent")
def update(actor, flow, context, request):
    pages = source(actor, flow, context)
    with scoped(actor) as db:
        # Serialise creation and the per-owner bound, including different contexts.
        db.execute(
            "select pg_advisory_xact_lock(hashtextextended(%s,0))",
            (actor["id"] + ":chat-memory",),
        )
        row = fetch(db, actor, flow, context, True)
        if row and not row["active"]:
            db.execute("delete from care.chat_memories where id=%s", (row["id"],))
            row = None
        if request.expected_version != (row["version"] if row else 0):
            deny("CHAT_MEMORY_CONFLICT", 409)
        if row:
            db.execute(
                "update care.chat_memories set text_size=%s,version=version+1 where id=%s",
                (request.text_size, row["id"]),
            )
        else:
            count = db.execute(
                "select count(*) as n from care.chat_memories where actor_id=%s and expires_at>clock_timestamp()",
                (actor["id"],),
            ).fetchone()["n"]
            if count >= 30:
                deny("CHAT_MEMORY_LIMIT", 409)
            db.execute(
                "insert into care.chat_memories(actor_id,flow,context_key,text_size,source_signature) values(%s,%s,%s,%s,%s)",
                (
                    actor["id"],
                    flow,
                    context,
                    request.text_size,
                    signature(pages) if pages is not None else None,
                ),
            )
    audit(actor, "chat_memory_consent", None)
    return read(actor, flow, context)


@traced("memory.forget")
def forget(actor, flow, context, version, turn_id=None):
    # Owners may erase memory even if a source is no longer readable/ready.
    role(actor, flow)
    with scoped(actor) as db:
        row = fetch(db, actor, flow, context, True)
        if not row:
            return metadata()
        if row["version"] != version:
            deny("CHAT_MEMORY_CONFLICT", 409)
        if turn_id:
            turns = [t for t in row["turns"] if t["id"] != turn_id]
            if len(turns) == len(row["turns"]):
                deny("CHAT_MEMORY_TURN_NOT_FOUND", 404)
            db.execute(
                "update care.chat_memories set turns=%s,version=version+1 where id=%s",
                (Jsonb(turns), row["id"]),
            )
        else:
            db.execute("delete from care.chat_memories where id=%s", (row["id"],))
    audit(actor, "chat_memory_forget", None)
    return read(actor, flow, context) if turn_id else metadata()


@traced("memory.prepare_turn")
def prepare(actor, flow, context, version, turn_id, question, pages=None):
    role(actor, flow)
    if version is None:
        return None, None
    if turn_id is None:
        deny("CHAT_MEMORY_TURN_REQUIRED", 422)
    with scoped(actor) as db:
        row = fetch(db, actor, flow, context)
    if not row or not row["active"]:
        deny("CHAT_MEMORY_EXPIRED", 409)
    if pages is not None and row["source_signature"] != signature(pages):
        deny("CHAT_MEMORY_SOURCE_CHANGED", 409)
    duplicate = next((t for t in row["turns"] if t["id"] == str(turn_id)), None)
    if duplicate:
        if duplicate["question"] != question:
            deny("CHAT_MEMORY_TURN_REUSED", 409)
        return row, duplicate
    if row["version"] != version:
        deny("CHAT_MEMORY_CONFLICT", 409)
    return row, None


@traced("memory.save_turn")
def append(actor, flow, context, row, turn_id, question, response, selected_date=None):
    if row is None:
        return None
    # Unsafe/boundary requests are never converted to persistent instructions.
    if response.get("intent") == "boundary" or response.get("action") in {
        "blocked_content",
        "guardrail_unavailable",
    }:
        return metadata(row)
    names = response.get("medicine_names", [])
    turn = {
        "id": str(turn_id),
        "question": question,
        "at": datetime.now(timezone.utc).isoformat(),
        "topic": response.get("intent", response.get("kind", "prescription_fact")),
        "medicine_name": names[0] if len(names) == 1 else None,
        "date": (
            str((response.get("brief") or {}).get("date", selected_date))
            if flow == "doctor"
            else None
        ),
    }
    with scoped(actor) as db:
        current = fetch(db, actor, flow, context, True)
        if not current or not current["active"]:
            deny("CHAT_MEMORY_EXPIRED", 409)
        existing = next((t for t in current["turns"] if t["id"] == str(turn_id)), None)
        if existing:
            if existing["question"] != question:
                deny("CHAT_MEMORY_TURN_REUSED", 409)
            return metadata(current)
        if current["version"] != row["version"]:
            deny("CHAT_MEMORY_CONFLICT", 409)
        turns = (current["turns"] + [turn])[-12:]
        current = db.execute(
            "update care.chat_memories set turns=%s,version=version+1 where id=%s and expires_at>clock_timestamp() returning *,true as active",
            (Jsonb(turns), current["id"]),
        ).fetchone()
        if not current:
            deny("CHAT_MEMORY_EXPIRED", 409)
    audit(actor, "chat_memory_saved_turn", None)
    return metadata(current)
