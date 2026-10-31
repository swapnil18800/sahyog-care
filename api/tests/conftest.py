"""Real provider + running HTTP API acceptance. No fake role selector/auth bypass."""

import json, os, secrets, subprocess, sys, uuid
from pathlib import Path
import httpx, psycopg, pytest
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.app.local import local_settings


class RedactedRuntime(dict):
    def __repr__(self):
        return "<local integration context: secrets redacted>"


@pytest.fixture(scope="session")
def runtime():
    s = local_settings()
    s["DB_URL"] = os.environ.get("DATABASE_URL", s["DB_URL"])
    from urllib.parse import urlsplit

    if not urlsplit(s["DB_URL"]).path.startswith("/sahyog_test_"):
        raise RuntimeError(
            "Use scripts/app/local.py acceptance; tests require an isolated temporary database"
        )
    secret = s.get("SECRET_KEY", s["SERVICE_ROLE_KEY"])
    headers = {"Authorization": "Bearer " + secret, "apikey": secret}
    users = []
    actors = {}
    password = secrets.token_urlsafe(32)
    ids = [
        "patient-actor-001",
        "patient-actor-002",
        "caregiver-001",
        "doctor-actor-003",
        "doctor-actor-001",
        "front_desk-001",
        "compliance-001",
    ]
    with psycopg.connect(s["DB_URL"], row_factory=dict_row) as db:
        # Temporary test actors retain service scope but do not rebind operator accounts.
        for id in ids:
            source = db.execute(
                "select * from care.actors where id=%s", (id,)
            ).fetchone()
            aid = "test-" + uuid.uuid4().hex
            email = aid + "@demo.invalid"
            r = httpx.post(
                s["API_URL"] + "/auth/v1/admin/users",
                headers=headers,
                json={"email": email, "password": password, "email_confirm": True},
                timeout=15,
            )
            assert r.status_code == 200, "Provider test account creation failed"
            uid = r.json()["id"]
            users.append(uid)
            from psycopg.types.json import Jsonb

            db.execute(
                "insert into care.actors(id,subject,role,patient_ids,doctor_id) values(%s,%s,%s,%s,%s)",
                (
                    aid,
                    uid,
                    source["role"],
                    Jsonb(source["patient_ids"]),
                    source["doctor_id"],
                ),
            )
            if source["role"] == "caregiver":
                # One expired grant only: do not combine mutually exclusive dataset scenarios.
                grant = {
                    "id": "test-consent-" + aid,
                    "patient_id": "patient-001",
                    "grantee_actor_id": aid,
                    "purpose": "record_qa",
                    "resource_scope": ["document-001"],
                    "granted_at": "2026-10-27T12:00:00+05:30",
                    "expires_at": "2026-10-28T11:59:00+05:30",
                    "revoked_at": None,
                }
                db.execute(
                    "insert into care.fixtures values(%s,%s,%s)",
                    ("consents", grant["id"], Jsonb(grant)),
                )
            login = httpx.post(
                s["API_URL"] + "/auth/v1/token?grant_type=password",
                headers={"apikey": s.get("PUBLISHABLE_KEY", s["ANON_KEY"])},
                json={"email": email, "password": password},
                timeout=15,
            )
            assert login.status_code == 200, "Provider test sign-in failed: " + str(
                login.json().get("error_code", "unknown")
            )
            actors[id] = {"Authorization": "Bearer " + login.json()["access_token"]}
    yield RedactedRuntime(
        settings=s, actors=actors, admin_headers=headers, user_ids=users
    )
    # Remove provider credentials; test rows remain attributable in local audit.
    for uid in users:
        httpx.delete(
            s["API_URL"] + "/auth/v1/admin/users/" + uid, headers=headers, timeout=15
        )


@pytest.fixture(scope="session")
def client():
    with httpx.Client(
        base_url=os.environ.get("ACCEPTANCE_API_URL", "http://127.0.0.1:8000"),
        timeout=30,
    ) as c:
        yield c
