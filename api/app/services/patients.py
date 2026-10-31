"""Private profiles for provider-verified self-registration. Never trust signup metadata."""

from ..db import transaction
from ..errors import deny
from .core import fixture, fixtures


def ensure_patient(user):
    if (
        not user.get("email")
        or not user.get("email_confirmed_at")
        or user.get("is_anonymous")
    ):
        deny("VERIFIED_EMAIL_REQUIRED")
    with transaction() as db:
        actor = db.execute(
            "select care.ensure_patient_actor(%s) as actor", (user["id"],)
        ).fetchone()["actor"]
    return actor


def for_actor(actor):
    permitted = set(actor["patient_ids"])
    result = [
        {"id": r["id"], "display_name": r["display_name"]}
        for r in fixtures("patients")
        if r["id"] in permitted
    ]
    # Owner scope in SQL as well as role/subject resolution in the identity dependency.
    with transaction() as db:
        rows = db.execute(
            "select id,display_name from care.patient_profiles where actor_id=%s",
            (actor["id"],),
        ).fetchall()
    result.extend(r for r in rows if r["id"] in permitted)
    return result


def exists(patient_id):
    with transaction() as db:
        if db.execute(
            "select 1 from care.patient_profiles where id=%s", (patient_id,)
        ).fetchone():
            return
    fixture("patients", patient_id)
