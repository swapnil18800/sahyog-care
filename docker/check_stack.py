"""Live Docker journey and persistence checks; outputs only named PASS/FAIL results."""

import base64, hashlib, json, time, uuid
from pathlib import Path
import httpx
from docker.runtime import (
    load_accounts,
    settings,
    provider,
    DEFAULTS,
    private_write,
    managed_account_emails,
)


def check():
    # The acceptance journey must never silently spend on a live model route.
    response = httpx.get("http://api:8000/api/v1/health", timeout=10)
    response.raise_for_status()
    inference = response.json().get("inference", {})
    required = {"mia_enabled", "record_guardrail_enabled", "consultation_enabled"}
    if not required <= inference.keys():
        raise RuntimeError(
            "Inference status unavailable; update the API before running no-key acceptance"
        )
    if any(inference[key] for key in required):
        raise RuntimeError(
            "Live inference is enabled. Acceptance stopped before model calls; use python3 docker/verify_fresh.py for isolated no-key checks"
        )
    from scripts.app.check_seed import check as check_seed

    check_seed()
    s = settings()
    accounts = load_accounts()
    tokens = {}
    sessions = {}

    def passed(label):
        print("PASS:", label, flush=True)

    for account in accounts:
        r = httpx.post(
            "http://auth:9999/token?grant_type=password",
            headers={"apikey": s["anon_key"]},
            json={"email": account["email"], "password": account["password"]},
            timeout=15,
        )
        if r.status_code != 200:
            raise RuntimeError("Account login failed")
        sessions[account["email"]] = {**r.json(), "expires_at": int(time.time()) + 3600}
        tokens[account["email"]] = {
            "Authorization": "Bearer " + r.json()["access_token"]
        }
    passed(
        str(len(accounts))
        + " saved local accounts sign in with their persisted passwords"
    )
    default_emails = managed_account_emails(accounts)
    credential_digest = hashlib.sha256(
        json.dumps(
            sorted(
                [r for r in accounts if r["email"] in default_emails],
                key=lambda r: r["email"],
            ),
            sort_keys=True,
        ).encode()
    ).hexdigest()
    config_digest = hashlib.sha256(json.dumps(s, sort_keys=True).encode()).hexdigest()
    checkpoint_path = Path("/private/verification/checkpoint.json")
    checkpoint = (
        json.loads(checkpoint_path.read_text()) if checkpoint_path.exists() else None
    )
    if checkpoint:
        previous_emails = set(
            checkpoint.get(
                "default_emails", {r[1] for r in DEFAULTS} - {"riya@sahyog.demo"}
            )
        )
        previous_digest = hashlib.sha256(
            json.dumps(
                sorted(
                    [r for r in accounts if r["email"] in previous_emails],
                    key=lambda r: r["email"],
                ),
                sort_keys=True,
            ).encode()
        ).hexdigest()
        # Additive private gateway/UI settings preserve every prior credential.
        schema = checkpoint.get("config_schema", 1)
        excluded = (
            {"litellm_db_password", "litellm_ui_password", "litellm_salt_key"}
            if schema < 3
            else set()
        )
        if schema == 1:
            excluded.add("litellm_proxy_key")
        previous_settings = {
            key: value for key, value in s.items() if key not in excluded
        }
        expected_config = hashlib.sha256(
            json.dumps(previous_settings, sort_keys=True).encode()
        ).hexdigest()
        assert (
            checkpoint["credentials"] == previous_digest
            and checkpoint["config"] == expected_config
        )
        if schema < 3:
            checkpoint.update(config=config_digest, config_schema=3)
            private_write(checkpoint_path, json.dumps(checkpoint))
        passed(
            "default passwords, provider subjects and local signing/database keys survived restart unchanged"
        )
        if set(checkpoint.get("default_emails", [])) != default_emails:
            checkpoint.update(
                credentials=credential_digest, default_emails=sorted(default_emails)
            )
            private_write(checkpoint_path, json.dumps(checkpoint))
    from api.app.db import transaction

    with transaction() as db:
        doctor_ids = {
            r["id"] for r in db.execute("select id from care.doctors").fetchall()
        }
        saved_actors = [r["actor_id"] for r in accounts if r["role"] == "doctor"]
        doctor_accounts = db.execute(
            "select id,doctor_id,subject from care.actors where role='doctor' and id=any(%s)",
            (saved_actors,),
        ).fetchall()
    assert doctor_ids <= {r["doctor_id"] for r in doctor_accounts if r["subject"]}
    passed(
        f"all {len(doctor_ids)} roster doctors have a saved, verified doctor login with assigned-doctor scope"
    )
    c = httpx.Client(base_url="http://api:8000/api/v1", timeout=20)

    def get(path, email="patient@sahyog.demo"):
        return c.get(path, headers=tokens[email])

    def post(path, body, email="patient@sahyog.demo"):
        return c.post(path, json=body, headers=tokens[email])

    assert c.get("/directory").status_code == 200 and c.get("/me").status_code == 401
    assert c.get("/me", headers={"Authorization": "Bearer invalid"}).status_code == 401
    assert (
        c.get("/me", headers={"Authorization": "Bearer " + s["anon_key"]}).status_code
        == 401
    )
    for email in [
        "patient@sahyog.demo",
        "clinician@sahyog.demo",
        "frontdesk@sahyog.demo",
        "audit@sahyog.demo",
    ]:
        assert get("/me", email).status_code == 200
    assert (
        get("/documents/document-001/pages", "caregiver@sahyog.demo").status_code == 200
    )
    assert (
        get(
            "/documents/document-001/pages", "expired-caregiver@sahyog.demo"
        ).status_code
        == 403
    )
    assert (
        get("/documents/document-001/pages", "other-patient@sahyog.demo").status_code
        == 403
    )
    assert (
        get("/documents/document-001/pages", "frontdesk@sahyog.demo").status_code == 403
    )
    passed(
        "guest/auth/role/patient boundaries and active versus expired caregiver consent"
    )

    names = [d["display_name"] for d in c.get("/directory").json()["items"]]
    assert "Dr Meera Iyer" in names and not any("Demo" in name for name in names)
    assert get("/me").json()["patients"][0]["display_name"] == "Arjun Rao"
    owned = get("/patients/patient-001/documents").json()["items"]
    assert {"document-101", "rx-document-101"} <= {d["id"] for d in owned}
    assert not any(d["id"] == "rx-document-001" for d in owned)
    assert (
        get("/documents/document-101/pages", "other-patient@sahyog.demo").status_code
        == 403
    )
    assert get("/documents/document-102/pages").status_code == 403
    assert (
        get("/documents/document-101/pages", "caregiver@sahyog.demo").status_code == 403
    )
    second = get(
        "/documents/rx-document-102/prescription", "other-patient@sahyog.demo"
    ).json()["fields"]
    assert {f["value"] for f in second if f["field"] == "medicine_name"} == {
        "Levothyroxine sodium",
        "Cetirizine hydrochloride",
    }
    assert any(
        f["field"] == "duration" and f["uncertainty"] and f["value"] is None
        for f in second
    )
    from api.app.db import transaction

    with transaction() as db:
        assert (
            db.execute(
                "select count(*) as n from care.fixtures where kind='clinical_cases'"
            ).fetchone()["n"]
            == 5
        )
        assert (
            db.execute(
                "select count(*) as n from care.fixtures where kind='pharmacy_catalog'"
            ).fetchone()["n"]
            == 4
        )
    passed(
        "natural names and four condition/medicine records loaded; patient ownership, caregiver scope and missing-duration uncertainty preserved"
    )

    directory = c.get("/directory").json()
    slot = directory["linked_slot_id"]
    mine = get("/bookings").json()["items"]
    booking = next((b for b in mine if b["encounter_id"] == "encounter-001"), None)
    if not booking:
        body = {
            "patient_id": "patient-001",
            "slot_id": slot,
            "idempotency_key": "docker-demo-linked-booking",
        }
        r = post("/bookings", body)
        assert r.status_code == 200
        booking = r.json()
    body = {k: booking[k] for k in ["patient_id", "slot_id", "idempotency_key"]}
    assert post("/bookings", body).json()["id"] == booking["id"]
    assert (
        post("/bookings", {**body, "idempotency_key": str(uuid.uuid4())}).status_code
        == 409
    )
    assert (
        post(
            "/bookings",
            {**body, "patient_id": "patient-002"},
            "other-patient@sahyog.demo",
        ).status_code
        == 409
    )
    if checkpoint:
        assert checkpoint["booking_id"] == booking["id"]
        assert get("/documents/" + checkpoint["upload_id"] + "/pages").json()["items"]
        from api.app.db import transaction

        with transaction() as db:
            saved = db.execute(
                "select hash from care.note_versions where encounter_id=%s and version=%s",
                ("encounter-001", checkpoint["signed_version"]),
            ).fetchone()
            assert saved["hash"] == checkpoint["signed_hash"]
        passed(
            "previous booking, uploaded bytes/page mapping and immutable signed-note hash survived restart"
        )
    passed("linked booking, same-key retry, foreign key reuse and claimed slot denial")
    q = post(
        "/questions",
        {
            "document_id": "document-001",
            "question": "What status is recorded for the historical encounter?",
        },
    ).json()
    citation = q["citations"][0]
    pages = get("/documents/document-001/pages").json()["items"]
    text = next(p["text"] for p in pages if p["page"] == citation["page"])
    assert text[citation["start"] : citation["end"]] == q["answer"] == citation["quote"]
    assert (
        post(
            "/questions",
            {"document_id": "document-001", "question": "What dose should I take?"},
        ).json()["answer"]
        is None
    )
    passed("owned factual answer resolves to its exact page span; dose advice withheld")
    raw = Path("/srv/data/synthetic/runtime/assets/prescription-101.pdf").read_bytes()
    upload = post(
        "/uploads",
        {
            "patient_id": "patient-001",
            "sha256": hashlib.sha256(raw).hexdigest(),
            "size_bytes": len(raw),
            "mime": "application/pdf",
        },
    ).json()
    assert (
        c.put(
            upload["url"].removeprefix("/api/v1"),
            content=raw,
            headers=tokens["patient@sahyog.demo"],
        ).status_code
        == 200
    )
    assert post("/documents/" + upload["id"] + "/complete", {}).status_code == 200
    for _ in range(30):
        docs = get("/patients/patient-001/documents").json()["items"]
        if next(d for d in docs if d["id"] == upload["id"])["state"] == "ready":
            break
        time.sleep(0.5)
    else:
        raise RuntimeError("Worker readiness timeout")
    assert (
        len(get("/documents/" + upload["id"] + "/prescription").json()["fields"]) == 8
    )
    assert (
        get(
            "/documents/" + upload["id"] + "/pages", "other-patient@sahyog.demo"
        ).status_code
        == 403
    )
    passed(
        "private volume upload processed by the running independent worker with cited fixture fields"
    )
    base = "/encounters/encounter-001"
    doctor = "clinician@sahyog.demo"
    assert get(base, "other-clinician@sahyog.demo").status_code == 403
    n = post(base + "/draft", {"scenario": "linked"}, doctor).json()
    w = get(base, doctor).json()
    assert w["encounter"]["appointment_id"] == booking["id"]
    turns = {t["id"]: t for t in w["transcript"]["turns"]}
    for field in n["soap"].values():
        e = field["evidence"]
        assert turns[e["turn_id"]]["text"][e["start"] : e["end"]] == e["quote"]
    edited = post(
        base + "/actions",
        {
            "action": "edit",
            "expected_version": n["version"],
            "soap_edits": {"subjective": "Reviewed the fictional source transcript."},
        },
        doctor,
    ).json()
    signed = post(
        base + "/actions",
        {"action": "simulate_sign", "expected_version": edited["version"]},
        doctor,
    ).json()
    assert signed["state"] == "simulated_signed" and not signed["clinical_approved"]
    assert (
        post(
            base + "/actions",
            {"action": "edit", "expected_version": signed["version"]},
            doctor,
        ).status_code
        == 409
    )
    preview = get(base + "/medication-preview", doctor).json()
    assert not preview["patient_visible"] and preview["patient_instructions"] is None
    assert preview["prior_prescription"]["doc_id"] == upload["id"]
    for scenario in ["patient_stated", "ambiguous"]:
        n = post(base + "/draft", {"scenario": scenario}, doctor).json()
        assert n["medicine_drafts"] == []
    assert (
        post(
            base + "/actions",
            {"action": "reject", "expected_version": n["version"]},
            doctor,
        ).json()["state"]
        == "rejected"
    )
    passed(
        "linked SOAP evidence, edit/version/sign/reject, assignment and medication publication gates"
    )
    assert (
        get("/audit").status_code == 403
        and get("/audit", "audit@sahyog.demo").status_code == 200
    )
    assert (
        post(
            "/symptoms",
            {
                "patient_id": "patient-001",
                "text": "Synthetic concern for a human review.",
            },
        ).json()["shortlist"]
        == []
    )
    assert (
        httpx.get(
            "http://gateway:8080/auth/v1/admin/users",
            headers={"Authorization": "Bearer " + s["service_key"]},
            timeout=15,
        ).status_code
        == 403
    )
    passed("metadata audit, handoff-only symptoms and blocked public admin API")
    r = httpx.get(
        "http://web:3000/api/v1/me", headers=tokens["patient@sahyog.demo"], timeout=20
    )
    assert r.status_code == 200 and r.json()["role"] == "patient"
    origin = "http://127.0.0.1:3000"
    preflight = httpx.options(
        "http://gateway:8080/auth/v1/token",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "apikey,content-type,authorization",
        },
        timeout=15,
    )
    assert (
        preflight.status_code == 204
        and preflight.headers.get("access-control-allow-origin") == origin
    )
    cookie = "base64-" + base64.urlsafe_b64encode(
        json.dumps(sessions["patient@sahyog.demo"]).encode()
    ).decode().rstrip("=")
    page = httpx.get(
        "http://web:3000/records", cookies={"sahyog-demo-auth": cookie}, timeout=20
    )
    assert page.status_code == 200 and not any(
        "sahyog-demo-auth=;" in h for h in page.headers.get_list("set-cookie")
    )
    passed(
        "Next.js API proxy, browser Auth CORS and server-side session cookie validation"
    )
    if not checkpoint:
        private_write(
            checkpoint_path,
            json.dumps(
                {
                    "credentials": credential_digest,
                    "default_emails": sorted(default_emails),
                    "config": config_digest,
                    "config_schema": 3,
                    "booking_id": booking["id"],
                    "upload_id": upload["id"],
                    "signed_version": signed["version"],
                    "signed_hash": signed["hash"],
                }
            ),
        )
    from docker.check_scheduling import check_scheduling

    check_scheduling(c, tokens["patient@sahyog.demo"], passed)
    from docker.check_preparation import check_preparation

    check_preparation(c, tokens, upload["id"], passed)
    from docker.check_reception import check_reception

    check_reception(c, tokens, passed)
    from docker.check_dashboards import check_dashboards

    check_dashboards(c, tokens, passed)
    from docker.check_consultations import check_consultations

    check_consultations(c, tokens, passed)
    from docker.check_doctor_brief import check_doctor_brief
    from docker.check_mia import check_mia

    check_doctor_brief(c, tokens, passed)
    check_mia(c, tokens, passed)
    from docker.check_prescription_intake import check_prescription_intake

    check_prescription_intake(c, tokens, passed)
    from docker.check_chat_memory import check as check_chat_memory

    check_chat_memory()
    from docker.check_tracking import check_tracking

    check_tracking(c, passed)
    from docker.check_patient_bookings import check_patient_bookings

    check_patient_bookings(c, tokens, passed)
    from docker.check_registration import check_registration

    registration = check_registration(s, c, passed)
    registered_path = Path("/private/verification/registered.json")
    if registered_path.exists():
        previous = json.loads(registered_path.read_text())
        from api.app.db import transaction

        with transaction() as db:
            assert db.execute(
                "select 1 from care.patient_profiles p join care.actors a on a.id=p.actor_id join auth.users u on u.id=a.subject where p.id=%s and a.subject=%s",
                (previous["patient_id"], previous["subject"]),
            ).fetchone()
            assert db.execute(
                "select 1 from care.appointments where id=%s and patient_id=%s",
                (previous["booking_id"], previous["patient_id"]),
            ).fetchone()
        passed("public Auth identity, private profile and appointment survived restart")
    else:
        private_write(registered_path, json.dumps(registration))
    c.close()
    print("All Docker checks passed. Test keys/passwords were not printed.", flush=True)
