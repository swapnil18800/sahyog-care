from .telemetry import traced
import httpx
from fastapi import Header
from . import config
from .db import transaction
from .errors import deny


@traced("auth.verify_session")
def actor(authorization: str | None = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        deny("SIGN_IN_REQUIRED", 401)
    token = authorization[7:]
    if len(token) > 8192:
        deny("INVALID_SESSION", 401)
    # Documented provider validation (/auth/v1/user) verifies signature/expiry/issuer.
    # Never authorize from a decoded JWT, cookie, publishable key or browser role.
    try:
        response = httpx.get(
            config.SUPABASE_URL + "/auth/v1/user",
            headers={
                "Authorization": "Bearer " + token,
                "apikey": config.SUPABASE_PUBLISHABLE_KEY,
            },
            timeout=8,
        )
        if response.status_code >= 500 or response.status_code == 429:
            deny("AUTH_PROVIDER_UNAVAILABLE", 503)
        if response.status_code != 200:
            deny("INVALID_OR_EXPIRED_SESSION", 401)
        user = response.json()
        subject = user["id"]
    except (httpx.HTTPError, KeyError, ValueError):
        deny("AUTH_PROVIDER_UNAVAILABLE", 503)
    with transaction() as db:
        row = db.execute(
            "select * from care.actors where subject=%s", (subject,)
        ).fetchone()
    if not row:
        from .services.patients import ensure_patient

        row = ensure_patient(user)
    from .services.core import quota

    quota(row)
    row["username"] = (user.get("email") or "account").partition("@")[0]
    return row
