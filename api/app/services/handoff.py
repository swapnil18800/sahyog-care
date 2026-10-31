import uuid
from ..db import transaction
from .access import patient_access
from .core import audit, fixtures


def request_handoff(actor, request):
    patient_access(actor, request.patient_id, "symptoms")
    with transaction() as db:
        id = str(uuid.uuid4())
        db.execute(
            "insert into care.handoffs(id,actor_id,patient_id) values(%s,%s,%s)",
            (id, actor["id"], request.patient_id),
        )
    audit(actor, "human_handoff", id)
    return {
        "id": id,
        "action": "human_handoff",
        "routine_route": None,
        "shortlist": [],
        "model_called": False,
        "clinical_approved": False,
        "message": "A review request is recorded here. Discuss your concern with a clinician; this app does not assess symptoms or recommend medicines. Direct appointment booking is also available.",
        "sources": [
            {"title": s["title"], "url": s.get("url")}
            for s in [
                s
                for s in fixtures("clinical_sources")
                if s["id"]
                in {
                    "icmr-diabetes",
                    "nhm-hypertension",
                    "nhs-levothyroxine",
                    "nhs-cetirizine",
                }
            ]
        ],
    }
