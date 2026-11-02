"""Real HTTP/Auth/PostgreSQL memory checks; only disposable synthetic identities."""

import secrets
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import httpx
from psycopg.types.json import Jsonb
from docker.runtime import configure, provider


def check():
    configure(admin=True)
    from api.app.db import transaction

    created = []
    try:
        tokens, actors = {}, {}
        for key, template in [
            ("patient", "patient-actor-001"),
            ("same_scope", "patient-actor-001"),
            ("foreign", "patient-actor-002"),
            ("doctor", "doctor-actor-003"),
            ("other_doctor", "doctor-actor-001"),
            ("staff", "front_desk-001"),
            ("caregiver", "caregiver-001"),
        ]:
            password = secrets.token_urlsafe(32)
            email = "memory-check-" + uuid.uuid4().hex + "@demo.invalid"
            user = provider(
                "POST",
                "/admin/users",
                json={"email": email, "password": password, "email_confirm": True},
            )
            ident = "memory-check-" + uuid.uuid4().hex
            with transaction() as db:
                source = db.execute(
                    "select * from care.actors where id=%s", (template,)
                ).fetchone()
                db.execute(
                    "insert into care.actors(id,subject,role,patient_ids,doctor_id) values(%s,%s,%s,%s,%s)",
                    (
                        ident,
                        user["id"],
                        source["role"],
                        Jsonb(source["patient_ids"]),
                        source["doctor_id"],
                    ),
                )
            created.append((ident, user["id"]))
            session = provider(
                "POST",
                "/token?grant_type=password",
                json={"email": email, "password": password},
            )
            actors[key] = ident
            tokens[key] = {"Authorization": "Bearer " + session["access_token"]}
        with httpx.Client(base_url="http://api:8000/api/v1", timeout=45) as c:
            path = "/chat-memory/prescription/rx-document-101"

            def get(path, who="patient"):
                return c.get(path, headers=tokens[who])

            def put(path, version, size="standard", who="patient"):
                return c.put(
                    path,
                    headers=tokens[who],
                    json={"expected_version": version, "text_size": size},
                )

            def question(text, version, ident=None):
                body = {"document_id": "rx-document-101", "question": text}
                if version is not None:
                    body.update(
                        memory_version=version, turn_id=ident or str(uuid.uuid4())
                    )
                return c.post("/questions", headers=tokens["patient"], json=body)

            assert c.get(path).status_code == 401
            assert get(path).json()["enabled"] is False
            assert question("Tell me about Metformin", None).status_code == 200
            assert get(path).json()["enabled"] is False
            enabled = put(path, 0).json()
            assert enabled["enabled"] and not enabled["turns"]
            assert (
                6.99
                < (
                    datetime.fromisoformat(enabled["expires_at"])
                    - datetime.now(timezone.utc)
                ).total_seconds()
                / 86400
                <= 7
            )
            first_id = str(uuid.uuid4())
            first = question("Tell me about Metformin", enabled["version"], first_id)
            assert first.status_code == 200
            saved = first.json()["memory"]
            restored = get(path).json()
            assert (
                len(restored["turns"]) == 1
                and restored["turns"][0]["response"]["kind"] == "general_education"
            )
            assert not get(path, "same_scope").json()["enabled"]
            for who in ["foreign", "doctor", "staff", "caregiver"]:
                assert get(path, who).status_code == 403
            replay = question("Tell me about Metformin", enabled["version"], first_id)
            assert (
                replay.status_code == 200
                and replay.json()["memory"]["version"] == saved["version"]
            )
            with transaction() as db:
                assert (
                    db.execute(
                        "select count(*) as n from care.guardrail_ai_attempts where request_id=%s",
                        (replay.headers["x-trace-id"],),
                    ).fetchone()["n"]
                    == 0
                )
            assert (
                question("Changed question", saved["version"], first_id).status_code
                == 409
            )
            preferred = put(path, saved["version"], "large").json()
            assert (
                preferred["expires_at"] == enabled["expires_at"]
                and preferred["text_size"] == "large"
            )
            assert (
                question(
                    "What are its common side effects?", saved["version"]
                ).status_code
                == 409
            )
            second = question("What are its common side effects?", preferred["version"])
            assert second.status_code == 200 and second.json()["medicine_names"] == [
                "Metformin"
            ]
            current = second.json()["memory"]
            forgotten = c.request(
                "DELETE",
                path + "/turns/" + first_id,
                headers=tokens["patient"],
                json={"expected_version": current["version"]},
            ).json()
            assert len(forgotten["turns"]) == 1 and forgotten["turns"][0]["response"][
                "medicine_names"
            ] == ["Metformin"]
            print(
                "PASS: opt-in only, seven-day fixed expiry, reload reconstruction, actor/document isolation, editable preference, single-exchange deletion, stale-version denial and idempotent replay without another moderation attempt",
                flush=True,
            )
            with transaction() as db:
                db.execute("set local role care_api")
                assert not db.execute("select id from care.chat_memories").fetchall()
                db.execute(
                    "select set_config('care.memory_actor',%s,true)",
                    (actors["same_scope"],),
                )
                assert not db.execute(
                    "select id from care.chat_memories where actor_id=%s",
                    (actors["patient"],),
                ).fetchall()
            with transaction() as db:
                assert not db.execute(
                    "select has_table_privilege('anon','care.chat_memories','select') as granted"
                ).fetchone()["granted"]
                assert not db.execute(
                    "select has_table_privilege('authenticated','care.chat_memories','select') as granted"
                ).fetchone()["granted"]
            doctor_day = get("/doctor/brief", "doctor").json()["date"]
            doctor_path = "/chat-memory/doctor/" + doctor_day
            assert get(doctor_path).status_code == 403
            doctor_memory = put(doctor_path, 0, who="doctor").json()

            def doctor_ask(text, version, ident=None):
                return c.post(
                    "/doctor/assistant",
                    headers=tokens["doctor"],
                    json={
                        "message": text,
                        "date": doctor_day,
                        "memory_version": version,
                        "turn_id": ident or str(uuid.uuid4()),
                    },
                )

            a = doctor_ask("When is my busiest hour?", doctor_memory["version"]).json()
            b = doctor_ask("What about tomorrow?", a["memory"]["version"]).json()
            assert b["intent"] == "busiest"
            assert get(doctor_path, "other_doctor").json()["enabled"] is False
            version = b["memory"]["version"]
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(
                    pool.map(
                        lambda _: doctor_ask("Show articles for my specialty", version),
                        range(2),
                    )
                )
            assert sorted(r.status_code for r in results) == [200, 409]
            current = get(doctor_path, "doctor").json()
            for _ in range(12):
                r = doctor_ask("Show articles for my specialty", current["version"])
                assert r.status_code == 200
                current = r.json()["memory"]
            restored_doctor = get(doctor_path, "doctor").json()
            assert (
                len(restored_doctor["turns"]) == len(restored_doctor["episodes"]) == 12
            )
            with transaction() as db:
                persisted = db.execute(
                    "select turns from care.chat_memories where actor_id=%s and flow='doctor'",
                    (actors["doctor"],),
                ).fetchone()["turns"]
                assert all(
                    set(t) == {"id", "question", "at", "topic", "medicine_name", "date"}
                    for t in persisted
                )
                db.execute(
                    "update care.chat_memories set expires_at=clock_timestamp()-interval '1 second' where actor_id=%s",
                    (actors["patient"],),
                )
            assert (
                question("Tell me about Metformin", forgotten["version"]).status_code
                == 409
            )
            assert not get(path).json()["enabled"]
            with transaction() as db:
                db.execute(
                    "update care.chat_memories set expires_at=clock_timestamp()-interval '1 second' where actor_id=%s",
                    (actors["doctor"],),
                )
                db.execute("set local role care_api")
                assert (
                    db.execute(
                        "select care.purge_expired_chat_memories() as removed"
                    ).fetchone()["removed"]
                    >= 1
                )
            assert not get(doctor_path, "doctor").json()["enabled"]
            print(
                "PASS: SQL RLS and browser-role denials; doctor follow-up memory, concurrent-turn conflict, twelve-exchange bound, source-free stored replies, expiry rejection and privileged expiry-only purge",
                flush=True,
            )
    finally:
        from api.app.db import transaction

        for ident, subject in created:
            with transaction() as db:
                db.execute(
                    "delete from care.actors where id=%s and subject=%s",
                    (ident, subject),
                )
            provider("DELETE", "/admin/users/" + subject)
        print(
            "Temporary memory-check identities and cascading memory rows removed; existing records retained.",
            flush=True,
        )


if __name__ == "__main__":
    check()
