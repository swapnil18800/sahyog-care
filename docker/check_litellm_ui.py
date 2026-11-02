"""Programmatic private admin login test; no credentials or tokens are displayed."""

import httpx


def check_litellm_ui(passed):
    from docker.runtime import settings
    from api.app.db import transaction

    values = settings()
    with httpx.Client(
        base_url="http://litellm:4000", timeout=20, follow_redirects=False
    ) as client:
        page = client.get("/ui/")
        assert page.status_code in {200, 301, 302, 307, 308}
        wrong = client.post(
            "/login", data={"username": "admin", "password": "incorrect-test-password"}
        )
        assert wrong.status_code in {400, 401, 403}
        login = client.post(
            "/login",
            data={"username": "admin", "password": values["litellm_ui_password"]},
        )
        assert login.status_code in {200, 302, 303, 307}, login.status_code
        # Never print the redirected URL or auth payload: they may include tokens.
        location = login.headers.get("location", "")
        assert (
            "/ui" in location
            or login.cookies
            or (login.status_code == 200 and "access_token" in login.json())
        )
        models = client.get(
            "/v1/models",
            headers={"Authorization": "Bearer " + values["litellm_proxy_key"]},
        )
        assert models.status_code == 200
        identifiers = {m["id"] for m in models.json()["data"]}
        assert {"jev", "google/gemini-2.5-flash-lite"} <= identifiers
        assert "guardrail" not in identifiers
    with transaction() as db:
        row = db.execute(
            "select has_schema_privilege('litellm_runtime','care','USAGE') as care,has_schema_privilege('litellm_runtime','auth','USAGE') as auth,has_table_privilege('litellm_runtime','care.medical_records','SELECT') as records"
        ).fetchone()
        assert not any(row.values())
    passed(
        "localhost LiteLLM admin UI, wrong-password denial, private operator login and configured model roster; isolated gateway role cannot read clinical/Auth schemas"
    )


if __name__ == "__main__":
    from docker.runtime import configure

    configure(admin=True)
    check_litellm_ui(lambda message: print("PASS: " + message))
