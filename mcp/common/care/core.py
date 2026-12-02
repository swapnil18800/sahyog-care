"""Errors, role checks and metadata-only audit shared by all services."""

from __future__ import annotations

from ..actors import Actor
from ..db import connect, now_ist


class CareError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message

    def to_dict(self) -> dict:
        return {"error": {"code": self.code, "message": self.message}}


def require_role(actor: Actor, *roles: str) -> None:
    if actor.role not in roles:
        raise CareError("FORBIDDEN_ROLE", f"This action is not available to the {actor.role} role.")


def audit(actor: Actor, action: str, resource: str, outcome: str) -> None:
    """Audit rows carry identifiers and outcomes only, never record or question text."""
    with connect() as db:
        db.execute(
            "insert into audit values(?,?,?,?,?,?)",
            (now_ist().isoformat(), actor.id, actor.role, action, resource, outcome),
        )


def patient_scope(actor: Actor, patient_id: str | None) -> str:
    """Which patient an actor may act for. Model-supplied IDs are requests, not grants."""
    if actor.role == "patient":
        if patient_id and patient_id != actor.patient_id:
            raise CareError("NOT_YOUR_RECORD", "Patients can only access their own information.")
        return actor.patient_id  # type: ignore[return-value]
    if actor.role == "frontdesk":
        if not patient_id:
            raise CareError("PATIENT_REQUIRED", "Front desk must name the patient (e.g. pat-001).")
        if patient_id not in actor.assigned_patients:
            raise CareError("NOT_ASSIGNED", "This patient is not assigned to your desk.")
        return patient_id
    raise CareError("FORBIDDEN_ROLE", f"The {actor.role} role cannot act for a patient here.")
