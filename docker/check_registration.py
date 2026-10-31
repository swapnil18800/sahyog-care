"""Real public Auth + API registration checks. Credentials stay only in process memory."""

from concurrent.futures import ThreadPoolExecutor
import uuid
import httpx


def check_registration(settings, client, passed):
    from api.app.db import transaction
    from docker.runtime import ensure_account

    auth = "http://gateway:8080/auth/v1"
    public = {"apikey": settings["anon_key"]}

    def register(origin):
        browser_headers = {**public, "Origin": origin}
        preflight = httpx.options(
            auth + "/signup",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "apikey,authorization,content-type,x-client-info,x-supabase-api-version",
            },
            timeout=15,
        )
        assert (
            preflight.status_code == 204
            and preflight.headers.get("access-control-allow-origin") == origin
        )
        assert "origin" in preflight.headers.get("vary", "").lower()
        assert {
            "apikey",
            "authorization",
            "content-type",
            "x-client-info",
            "x-supabase-api-version",
        } <= set(
            v.strip().lower()
            for v in preflight.headers["access-control-allow-headers"].split(",")
        )
        email = "signup-check-" + uuid.uuid4().hex + "@demo.invalid"
        password = uuid.uuid4().hex
        response = httpx.post(
            auth + "/signup",
            headers=browser_headers,
            json={
                "email": email,
                "password": password,
                "data": {
                    "role": "doctor",
                    "patient_ids": ["patient-001"],
                    "sahyog_operator": True,
                },
                "app_metadata": {"sahyog_operator": True},
            },
            timeout=20,
        )
        assert response.status_code == 200, "Public signup failed"
        assert response.headers.get_list("access-control-allow-origin") == [origin]
        data = response.json()
        assert data.get("access_token"), "Local signup did not return a session"
        assert not data["user"].get("app_metadata", {}).get("sahyog_operator")
        headers = {"Authorization": "Bearer " + data["access_token"]}
        with ThreadPoolExecutor(max_workers=4) as pool:
            profiles = list(
                pool.map(lambda _: client.get("/me", headers=headers), range(4))
            )
        assert all(r.status_code == 200 for r in profiles), "Patient setup failed"
        me = profiles[0].json()
        assert all(r.json() == me for r in profiles)
        assert me["role"] == "patient" and len(me["patients"]) == 1
        pid = me["patients"][0]["id"]
        assert pid == "patient-" + data["user"]["id"]
        with transaction() as db:
            assert (
                db.execute(
                    "select count(*) as n from care.patient_profiles where actor_id=%s",
                    (me["id"],),
                ).fetchone()["n"]
                == 1
            )
        duplicate = httpx.post(
            auth + "/signup",
            headers=browser_headers,
            json={"email": email, "password": uuid.uuid4().hex},
            timeout=20,
        )
        assert duplicate.status_code in {400, 422}
        login = httpx.post(
            auth + "/token?grant_type=password",
            headers=browser_headers,
            json={"email": email, "password": password},
            timeout=20,
        )
        assert (
            login.status_code == 200
        ), "Duplicate signup changed the original password"
        assert login.headers.get("access-control-allow-origin") == origin
        assert (
            client.get(
                "/me",
                headers={"Authorization": "Bearer " + login.json()["access_token"]},
            ).json()
            == me
        )
        return email, headers, pid, data["user"]["id"]

    email, headers, pid, subject = register("http://localhost:3000")
    _, other, other_pid, _ = register("http://127.0.0.1:3000")
    rejected = httpx.options(
        auth + "/signup",
        headers={
            "Origin": "http://untrusted.example",
            "Access-Control-Request-Method": "POST",
        },
        timeout=15,
    )
    assert "access-control-allow-origin" not in rejected.headers
    assert other_pid != pid
    assert (
        client.get("/patient/overview", headers=headers).json()["appointment"] is None
    )
    assert client.get("/patients/" + pid + "/documents", headers=headers).json() == {
        "items": []
    }
    for path in [
        "/documents/document-001/pages",
        "/audit",
        "/encounters/encounter-001",
        "/patients/" + pid + "/documents",
    ]:
        assert client.get(path, headers=other).status_code == 403
    for path in [
        "/documents/document-001/pages",
        "/audit",
        "/encounters/encounter-001",
    ]:
        assert client.get(path, headers=headers).status_code == 403
    update = httpx.put(
        auth + "/user",
        headers={**public, **headers},
        json={"data": {"role": "compliance", "patient_ids": ["patient-001"]}},
        timeout=15,
    )
    assert update.status_code == 200
    assert client.get("/me", headers=headers).json()["role"] == "patient"
    try:
        ensure_account([], "doctor-actor-001", email, "doctor", "Collision test")
    except RuntimeError:
        pass
    else:
        raise AssertionError("Public email could be reassigned to staff")
    directory = client.get("/directory").json()
    slots = [
        s
        for d in directory["items"]
        for s in d["slots"]
        if s["id"] != directory["linked_slot_id"]
    ]
    assert slots, "No free synthetic slot available for signup test"
    body = {
        "patient_id": pid,
        "slot_id": slots[-1]["id"],
        "idempotency_key": str(uuid.uuid4()),
    }
    assert (
        client.post(
            "/bookings", json={**body, "patient_id": "patient-001"}, headers=headers
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/bookings", json={**body, "front_desk_override": True}, headers=headers
        ).status_code
        == 403
    )
    booked = client.post("/bookings", json=body, headers=headers)
    assert booked.status_code == 200, "New patient booking failed"
    overview = client.get("/patient/overview", headers=headers).json()["appointment"]
    assert overview["id"] == booked.json()["id"] and overview["patient_id"] == pid
    assert client.get("/patient/overview", headers=other).json()["appointment"] is None
    assert (
        client.post("/bookings", json=body, headers=headers).json()["id"]
        == booked.json()["id"]
    )
    assert (
        client.post(
            "/bookings", json={**body, "patient_id": other_pid}, headers=other
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/bookings",
            json={**body, "idempotency_key": str(uuid.uuid4())},
            headers=headers,
        ).status_code
        == 409
    )
    with transaction() as db:
        assert not db.execute(
            "select has_function_privilege('anon','care.ensure_patient_actor(uuid)','EXECUTE') as allowed"
        ).fetchone()["allowed"]
        assert not db.execute(
            "select has_function_privilege('authenticated','care.ensure_patient_actor(uuid)','EXECUTE') as allowed"
        ).fetchone()["allowed"]
    passed(
        "signup preflight, actual registration and password login work from localhost and 127.0.0.1; untrusted origin receives no CORS grant"
    )
    passed(
        "public signup creates one private patient under concurrent first access; duplicate signup preserves login"
    )
    passed(
        "signup/updated metadata cannot grant staff/demo access; operator email collision and browser SQL execution denied"
    )
    passed(
        "new patient booking, same-key retry, foreign key reuse, stale slot and staff override boundaries"
    )
    return {"subject": subject, "patient_id": pid, "booking_id": booked.json()["id"]}
