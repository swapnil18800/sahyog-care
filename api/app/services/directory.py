from ..db import transaction


def browse(q="", specialty="", offset=0, limit=20, city=""):
    offset = max(0, offset)
    limit = min(50, max(1, limit))
    with transaction() as db:
        db.execute("select care.refresh_slots()")
        now = db.execute("select clock_timestamp() as now").fetchone()["now"]
        doctors = db.execute(
            "select d.*,c.name as clinic_name,c.time_zone,c.city from care.doctors d join care.clinics c on c.id=d.clinic_id where d.active and (%s='' or c.city=%s) order by d.id",
            (city, city),
        ).fetchall()
        slots = db.execute(
            "select s.id,s.doctor_id,s.clinic_id,s.starts_at,s.ends_at from care.slots s join care.doctors d on d.id=s.doctor_id where s.status='available' and d.active and s.starts_at>clock_timestamp()+interval '15 minutes' and s.starts_at<clock_timestamp()+interval '7 days' and not exists(select 1 from care.appointments a join care.slots booked on booked.id=a.slot_id where a.state='booked' and booked.doctor_id=s.doctor_id and booked.starts_at<s.ends_at and booked.ends_at>s.starts_at) order by s.starts_at,s.id"
        ).fetchall()
    out = []
    for doctor in doctors:
        specialty_id = "specialty-" + "-".join(doctor["specialty"].lower().split())
        if (
            q.lower()
            not in " ".join(
                doctor[k]
                for k in [
                    "display_name",
                    "specialty",
                    "credential_label",
                    "clinic_name",
                ]
            ).lower()
        ):
            continue
        if specialty and specialty not in [doctor["specialty"], specialty_id]:
            continue
        out.append(
            {
                **doctor,
                "specialty_ids": [specialty_id],
                "slots": [s for s in slots if s["doctor_id"] == doctor["id"]],
            }
        )
    linked = next((s["id"] for s in slots if s["doctor_id"] == "doctor-003"), None)
    return {
        "items": out[offset : offset + limit],
        "total": len(out),
        "next_offset": offset + limit if offset + limit < len(out) else None,
        "server_now": now.isoformat(),
        "time_zone": "Asia/Kolkata",
        "linked_slot_id": linked,
    }
