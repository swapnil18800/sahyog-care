from ..telemetry import traced
from datetime import datetime
from ..config import utc_now
from ..errors import deny
from .core import fixtures, audit


@traced("access.patient_scope")
def patient_access(actor, patient_id, purpose, resource=None):
    if actor["role"] == "patient" and patient_id in actor["patient_ids"]:
        return
    if (
        actor["role"] == "front_desk"
        and purpose == "booking"
        and patient_id in actor["patient_ids"]
    ):
        return
    if actor["role"] == "caregiver" and purpose == "record_qa":
        now = utc_now()
        for c in fixtures("consents"):
            if (
                c["patient_id"] == patient_id
                and c["grantee_actor_id"] == actor["id"]
                and c["purpose"] == purpose
                and not c["revoked_at"]
                and datetime.fromisoformat(c["granted_at"])
                <= now
                < datetime.fromisoformat(c["expires_at"])
                and resource in c["resource_scope"]
            ):
                return
    audit(actor, purpose, resource or patient_id, "deny")
    deny()


@traced("access.encounter_assignment")
def encounter_access(actor, encounter):
    if actor["role"] != "doctor" or actor.get("doctor_id") != encounter["doctor_id"]:
        audit(actor, "encounter", encounter["id"], "deny")
        deny("ENCOUNTER_NOT_ASSIGNED")
