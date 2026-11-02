import json
from pathlib import Path
from psycopg.types.json import Jsonb
from .db import transaction


def seed():
    data = json.loads((Path(__file__).resolve().parents[1] / "seed.json").read_text())
    with transaction() as db:
        for migration in sorted(
            (Path(__file__).resolve().parents[1] / "migrations").glob("*.sql")
        ):
            db.execute(migration.read_text())
        for kind, rows in data["tables"].items():
            if kind in {"doctors", "clinics", "demo_patient_visits"}:
                # Operational tables own these; avoid a second stale fixture copy.
                continue
            for row in rows:
                if kind == "actors":
                    db.execute(
                        "insert into care.actors(id,role,patient_ids,doctor_id) values(%s,%s,%s,%s) on conflict(id) do nothing",
                        (
                            row["id"],
                            row["role"],
                            Jsonb(row.get("allowed_patient_ids", [])),
                            row.get("doctor_id"),
                        ),
                    )
                else:
                    # Explicit versioned presentation/clinical projection upgrades; runtime
                    # uploads, identities, bookings and append-only notes are never replaced.
                    upgrade = (
                        row.get("presentation_version") == "mvp1.v1.2"
                        or row.get("schema_version")
                        in {"mvp1.v1.2", "mvp1.v1.3", "sahyog.patient-demo.v1"}
                        or kind == "clinical_sources"
                    )
                    conflict = (
                        "do update set payload=excluded.payload"
                        if upgrade
                        else "do nothing"
                    )
                    db.execute(
                        "insert into care.fixtures values(%s,%s,%s) on conflict(kind,id) "
                        + conflict,
                        (kind, row["id"], Jsonb(row)),
                    )
        from .services.scheduling import seed_operational

        seed_operational(db, data["tables"])
    from .services.demo_patients import seed_visits

    seed_visits(data["tables"].get("demo_patient_visits", []))
    from .services.doctor_demo_appointments import seed_doctor_appointments

    seed_doctor_appointments()
    print(
        "Schema and development projection loaded; no passwords or auth subjects seeded."
    )


if __name__ == "__main__":
    seed()
