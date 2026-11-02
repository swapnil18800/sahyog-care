"""Runtime-only local orchestration. Never print generated keys/passwords in service logs.
Private volume files are for programs/the human operator, and remain no-read for agents.
"""

import argparse, json, os, re, secrets, shlex, sys, time, uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/srv")
sys.path.insert(0, str(ROOT))
RUNTIME = Path("/runtime")
ACCOUNT_FILE = Path("/private/accounts/accounts.json")


def private_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.parent.chmod(0o700)
    temporary = path.with_suffix(path.suffix + ".tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(data)
    temporary.replace(path)
    path.chmod(0o600)


def shell_file(path, values, public=False):
    private_write(
        path,
        "".join(
            "export " + k + "=" + shlex.quote(str(v)) + "\n" for k, v in values.items()
        ),
    )
    if public:
        path.parent.chmod(0o755)
        path.chmod(0o644)


def generate():
    import jwt

    path = RUNTIME / "secrets.json"
    if path.exists():
        settings = json.loads(path.read_text())
    else:
        settings = {
            k: secrets.token_hex(32)
            for k in [
                "db_password",
                "auth_db_password",
                "api_db_password",
                "jwt_secret",
            ]
        }
        settings["machine_id"] = str(uuid.uuid4())
        settings["created_at"] = datetime.now(timezone.utc).isoformat()
        for role, key in [("anon", "anon_key"), ("service_role", "service_key")]:
            settings[key] = jwt.encode(
                {
                    "role": role,
                    "iss": "sahyog-local",
                    "iat": int(time.time()),
                    "exp": int(time.time()) + 10 * 365 * 86400,
                },
                settings["jwt_secret"],
                algorithm="HS256",
            )
        private_write(path, json.dumps(settings))
    # A separate machine-local credential protects the internal model proxy.
    # Existing installations gain this key once without rotating Auth/DB keys.
    if "litellm_proxy_key" not in settings:
        settings["litellm_proxy_key"] = "sk-" + secrets.token_urlsafe(40)
        private_write(path, json.dumps(settings))
    # Independent local admin/database credentials for the gateway UI.
    dashboard_changed = False
    for key in ("litellm_db_password", "litellm_ui_password", "litellm_salt_key"):
        if key not in settings:
            settings[key] = secrets.token_hex(32)
            dashboard_changed = True
    if dashboard_changed:
        private_write(path, json.dumps(settings))
    shell_file(
        RUNTIME / "db.env",
        {
            "POSTGRES_PASSWORD": settings["db_password"],
            "AUTH_DB_PASSWORD": settings["auth_db_password"],
            "CARE_DB_PASSWORD": settings["api_db_password"],
        },
    )
    shell_file(
        RUNTIME / "auth.env",
        {
            "GOTRUE_API_HOST": "0.0.0.0",
            "GOTRUE_API_PORT": "9999",
            "API_EXTERNAL_URL": "http://127.0.0.1:54321/auth/v1",
            "GOTRUE_SITE_URL": "http://127.0.0.1:3000",
            "GOTRUE_URI_ALLOW_LIST": "http://127.0.0.1:3000/**,http://localhost:3000/**",
            "GOTRUE_DB_DRIVER": "postgres",
            "GOTRUE_DB_DATABASE_URL": "postgres://supabase_auth_admin:"
            + settings["auth_db_password"]
            + "@db:5432/postgres?search_path=auth",
            "GOTRUE_JWT_SECRET": settings["jwt_secret"],
            "GOTRUE_JWT_EXP": "3600",
            "GOTRUE_JWT_AUD": "authenticated",
            "GOTRUE_JWT_ISSUER": "http://127.0.0.1:54321/auth/v1",
            "GOTRUE_JWT_ADMIN_ROLES": "service_role",
            "GOTRUE_PASSWORD_MIN_LENGTH": "8",
            "GOTRUE_DISABLE_SIGNUP": "false",
            "GOTRUE_EXTERNAL_EMAIL_ENABLED": "true",
            "GOTRUE_MAILER_AUTOCONFIRM": "true",
            "GOTRUE_EXTERNAL_PHONE_ENABLED": "false",
            "GOTRUE_LOG_LEVEL": "error",
            "GOTRUE_RATE_LIMIT_EMAIL_SENT": "100",
            "GOTRUE_RATE_LIMIT_TOKEN_REFRESH": "300",
            "GOTRUE_RATE_LIMIT_VERIFY": "300",
        },
    )
    shell_file(
        Path("/public-config/web.env"),
        {
            "NEXT_PUBLIC_SUPABASE_URL": "http://127.0.0.1:54321",
            "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY": settings["anon_key"],
            "API_ORIGIN": "http://api:8000",
            "SUPABASE_INTERNAL_URL": "http://gateway:8080",
        },
        public=True,
    )
    print(
        "Local configuration ready. Keys retained in the private Docker volume; no cloud account required."
    )


def settings():
    return json.loads((RUNTIME / "secrets.json").read_text())


def configure(admin=False):
    s = settings()
    os.environ.update(
        DATABASE_URL="postgresql://"
        + (
            "postgres:" + s["db_password"]
            if admin
            else "care_runtime:" + s["api_db_password"]
        )
        + "@db:5432/postgres",
        SUPABASE_URL="http://gateway:8080",
        SUPABASE_PUBLISHABLE_KEY=s["anon_key"],
        SUPABASE_SECRET_KEY=s["service_key"],
        PRIVATE_STORAGE_ROOT="/private/uploads",
        STORAGE_BACKEND="local",
        SAHYOG_DOCKER="1",
        LITELLM_PROXY_KEY=s["litellm_proxy_key"],
    )
    return s


def provider(method, path, **kwargs):
    import httpx

    s = settings()
    headers = {
        "Authorization": "Bearer " + s["service_key"],
        "apikey": s["service_key"],
    }
    r = httpx.request(
        method, "http://auth:9999" + path, headers=headers, timeout=20, **kwargs
    )
    if r.status_code >= 300:
        raise RuntimeError(
            "Local auth provisioning failed (status "
            + str(r.status_code)
            + "); response/credentials withheld"
        )
    return r.json() if r.content else {}


DEFAULTS = [
    (
        "patient-actor-003",
        "riya@sahyog.demo",
        "patient",
        "Riya Sharma: hypertension records, booking history and dashboard",
    ),
    (
        "patient-actor-001",
        "patient@sahyog.demo",
        "patient",
        "Direct booking, records, upload and symptom handoff",
    ),
    (
        "patient-actor-002",
        "other-patient@sahyog.demo",
        "patient",
        "Patient 02; foreign-record denial",
    ),
    (
        "caregiver-001",
        "caregiver@sahyog.demo",
        "caregiver",
        "Active consent for document-001 only",
    ),
    (
        "local-caregiver-expired",
        "expired-caregiver@sahyog.demo",
        "caregiver",
        "Expired consent; access denied",
    ),
    (
        "doctor-actor-003",
        "clinician@sahyog.demo",
        "doctor",
        "Assigned encounter; SOAP and medication preview",
    ),
    (
        "doctor-actor-001",
        "other-clinician@sahyog.demo",
        "doctor",
        "Unassigned encounter; access denied",
    ),
    (
        "front_desk-001",
        "frontdesk@sahyog.demo",
        "front_desk",
        "Attributed booking for patient-001",
    ),
    ("compliance-001", "audit@sahyog.demo", "compliance", "Metadata-only audit view"),
]


def load_accounts():
    return json.loads(ACCOUNT_FILE.read_text()) if ACCOUNT_FILE.exists() else []


def save_accounts(rows):
    private_write(ACCOUNT_FILE, json.dumps(rows, indent=2))


def ensure_account(rows, actor_id, email, role, flow):
    from api.app.db import transaction
    from psycopg.types.json import Jsonb

    row = next((r for r in rows if r["email"] == email), None)
    if row is None:
        users = provider("GET", "/admin/users", params={"per_page": 1000}).get(
            "users", []
        )
        existing = next((u for u in users if u.get("email") == email), None)
        if existing and not existing.get("app_metadata", {}).get("sahyog_operator"):
            raise RuntimeError(
                "Email already registered outside operator setup; no staff access was assigned"
            )
        row = {
            "actor_id": actor_id,
            "email": email,
            "role": role,
            "flow": flow,
            "password": secrets.token_urlsafe(24),
            "subject": None,
        }
        rows.append(row)
        save_accounts(rows)  # Persist the plan before contacting provider: retry-safe.
    if row["actor_id"] != actor_id or row["role"] != role:
        raise RuntimeError(
            "Existing account mapping differs; refusing to change access"
        )
    if row.get("subject"):
        user = provider("GET", "/admin/users/" + row["subject"])
    else:
        users = provider("GET", "/admin/users", params={"per_page": 1000}).get(
            "users", []
        )
        old = next((u for u in users if u.get("email") == email), None)
        if old and not old.get("app_metadata", {}).get("sahyog_operator"):
            raise RuntimeError("Existing public account cannot be reassigned by setup")
        user = (
            provider(
                "PUT",
                "/admin/users/" + old["id"],
                json={"password": row["password"], "email_confirm": True},
            )
            if old
            else provider(
                "POST",
                "/admin/users",
                json={
                    "email": email,
                    "password": row["password"],
                    "email_confirm": True,
                    "app_metadata": {"sahyog_operator": True},
                },
            )
        )
        row["subject"] = user["id"]
        save_accounts(rows)
    with transaction() as db:
        actor = db.execute(
            "select * from care.actors where id=%s", (actor_id,)
        ).fetchone()
        if not actor:
            raise RuntimeError("Unknown actor; refusing account mapping")
        db.execute(
            "update care.actors set subject=%s where id=%s", (user["id"], actor_id)
        )


def managed_account_emails(rows):
    """Non-secret set of default identities, including once-provisioned roster doctors."""
    return {r[1] for r in DEFAULTS} | {
        r["email"] for r in rows if r.get("flow", "").startswith("Doctor roster: ")
    }


def ensure_doctor_accounts(rows):
    """Provision one attributable login per DB doctor without remapping existing staff."""
    from api.app.db import transaction
    from psycopg.types.json import Jsonb

    with transaction() as db:
        doctors = db.execute(
            "select id,display_name from care.doctors order by id"
        ).fetchall()
        actors = db.execute(
            "select id,subject,doctor_id from care.actors where role='doctor'"
        ).fetchall()
    mapped = {a["id"]: a for a in actors}
    for doctor in doctors:
        # Existing saved defaults/custom accounts for this doctor are already sufficient.
        existing = next(
            (
                r
                for r in rows
                if r["role"] == "doctor"
                and r["actor_id"] in mapped
                and mapped[r["actor_id"]]["doctor_id"] == doctor["id"]
            ),
            None,
        )
        if existing:
            continue
        actor_id = "doctor-roster-" + doctor["id"]
        slug = re.sub(
            r"[^a-z0-9]+",
            ".",
            re.sub(r"^dr\.?\s+", "", doctor["display_name"], flags=re.I).lower(),
        ).strip(".")
        if not slug:
            slug = doctor["id"]
        email = slug + "@sahyog.demo"
        if any(r["email"] == email for r in rows):
            email = slug + "." + doctor["id"] + "@sahyog.demo"
        with transaction() as db:
            db.execute(
                "insert into care.actors(id,role,patient_ids,doctor_id) values(%s,'doctor',%s,%s) on conflict do nothing",
                (actor_id, Jsonb([]), doctor["id"]),
            )
            actor = db.execute(
                "select role,doctor_id,subject from care.actors where id=%s",
                (actor_id,),
            ).fetchone()
            planned = next((r for r in rows if r["actor_id"] == actor_id), None)
            if (
                actor["role"] != "doctor"
                or actor["doctor_id"] != doctor["id"]
                or (actor["subject"] and not planned)
            ):
                raise RuntimeError(
                    "Doctor account mapping conflict; existing access preserved"
                )
        ensure_account(
            rows, actor_id, email, "doctor", "Doctor roster: " + doctor["display_name"]
        )
    return len(doctors)


def setup_litellm_database():
    """Isolate the gateway UI from care/Auth tables; never display credentials."""
    import psycopg
    from psycopg import sql

    values = settings()
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db:
        exists = db.execute(
            "select 1 from pg_roles where rolname='litellm_runtime'"
        ).fetchone()
        operation = "alter" if exists else "create"
        db.execute(
            sql.SQL(
                operation
                + " role litellm_runtime login noinherit nosuperuser nocreatedb nocreaterole password {} connection limit 20"
            ).format(sql.Literal(values["litellm_db_password"]))
        )
        if not db.execute(
            "select 1 from pg_database where datname='sahyog_litellm'"
        ).fetchone():
            db.execute("create database sahyog_litellm owner litellm_runtime")
        db.execute("revoke connect on database sahyog_litellm from public")
        db.execute("grant connect on database sahyog_litellm to litellm_runtime")


def setup():
    configure(admin=True)
    setup_litellm_database()
    from api.app.seed import seed
    from api.app.db import transaction
    from psycopg.types.json import Jsonb

    seed()
    with transaction() as db:
        db.execute("grant care_api to care_runtime with inherit true")
        db.execute("alter role care_runtime inherit")
        db.execute(
            "insert into care.actors(id,role,patient_ids) values('local-caregiver-expired','caregiver',%s) on conflict do nothing",
            (Jsonb(["patient-001"]),),
        )
        grant = {
            "id": "local-expired-consent",
            "patient_id": "patient-001",
            "grantee_actor_id": "local-caregiver-expired",
            "purpose": "record_qa",
            "resource_scope": ["document-001"],
            "granted_at": "2026-10-27T12:00:00+05:30",
            "expires_at": "2026-10-28T11:59:00+05:30",
            "revoked_at": None,
        }
        db.execute(
            "insert into care.fixtures values(%s,%s,%s) on conflict do nothing",
            ("consents", grant["id"], Jsonb(grant)),
        )
    rows = load_accounts()
    for aid, email, role, flow in DEFAULTS:
        ensure_account(rows, aid, email, role, flow)
    doctor_count = ensure_doctor_accounts(rows)
    for row in list(rows):
        if not row.get("subject"):
            ensure_account(
                rows, row["actor_id"], row["email"], row["role"], row["flow"]
            )
    print(
        f"Setup complete: {len(managed_account_emails(rows))} default local test accounts ready, covering all {doctor_count} doctors. Passwords are saved privately; use the accounts command to view them."
    )


def account_command(args):
    configure(admin=True)
    if args.operation == "dashboard":
        # Human-only credential display, never invoked by acceptance/agent tools.
        values = settings()
        print("LiteLLM dashboard: http://127.0.0.1:4000/ui")
        print("Username: admin")
        print("Password: " + values["litellm_ui_password"])
        return
    rows = load_accounts()
    if args.operation == "create":
        if not args.email or not args.role:
            raise RuntimeError("create requires --email and --role")
        if len(args.email) > 254 or not re.fullmatch(
            r"[A-Za-z0-9.!#$%&\'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+",
            args.email,
        ):
            raise RuntimeError("Enter a valid demo email address")
        if any(r["email"] == args.email for r in rows):
            raise RuntimeError("Email already exists; account preserved")
        if any(
            u.get("email") == args.email
            for u in provider("GET", "/admin/users", params={"per_page": 1000}).get(
                "users", []
            )
        ):
            raise RuntimeError("Email already registered; existing account preserved")
        from api.app.db import transaction
        from psycopg.types.json import Jsonb

        templates = {
            "patient": "patient-actor-001",
            "caregiver": "caregiver-001",
            "clinician": "doctor-actor-003",
            "doctor": "doctor-actor-003",
            "front-desk": "front_desk-001",
            "audit": "compliance-001",
        }
        template = templates[args.role]
        aid = "local-" + uuid.uuid4().hex
        with transaction() as db:
            t = db.execute(
                "select * from care.actors where id=%s", (template,)
            ).fetchone()
            db.execute(
                "insert into care.actors(id,role,patient_ids,doctor_id) values(%s,%s,%s,%s)",
                (aid, t["role"], Jsonb(t["patient_ids"]), t["doctor_id"]),
            )
            if t["role"] == "caregiver":
                c = db.execute(
                    "select payload from care.fixtures where kind='consents' and id='consent-001'"
                ).fetchone()["payload"]
                c["id"] = "consent-" + aid
                c["grantee_actor_id"] = aid
                db.execute(
                    "insert into care.fixtures values(%s,%s,%s)",
                    ("consents", c["id"], Jsonb(c)),
                )
        ensure_account(
            rows, aid, args.email, t["role"], "Custom local " + args.role + " account"
        )
        print(
            "Created and saved:",
            args.email,
            "(" + args.role + "). Run accounts list to view the generated password.",
        )
    else:
        # This explicit human operator command is the only credential display path.
        requested_role = {
            "clinician": "doctor",
            "front-desk": "front_desk",
            "audit": "compliance",
        }.get(args.role, args.role)
        for r in rows:
            if requested_role and r["role"] != requested_role:
                continue
            print(
                r["email"]
                + " | "
                + r["role"]
                + " | "
                + r["password"]
                + " | "
                + r["flow"]
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument(
        "command", choices=["generate", "setup", "api", "worker", "accounts", "check"]
    )
    p.add_argument(
        "operation", nargs="?", default="list", choices=["list", "create", "dashboard"]
    )
    p.add_argument("--email")
    p.add_argument(
        "--role",
        choices=["patient", "caregiver", "doctor", "clinician", "front-desk", "audit"],
    )
    a = p.parse_args()
    try:
        if a.command == "generate":
            generate()
        elif a.command == "setup":
            setup()
        elif a.command == "accounts":
            account_command(a)
        elif a.command == "check":
            configure(admin=True)
            from docker.check_stack import check

            check()
        else:
            configure()
            command = (
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "api.app.main:app",
                    "--host",
                    "0.0.0.0",
                    "--port",
                    "8000",
                    "--no-access-log",
                ]
                if a.command == "api"
                else [sys.executable, "-m", "api.app.worker"]
            )
            os.execv(sys.executable, command)
    except Exception as exc:
        print("Failure category: " + type(exc).__name__, file=sys.stderr)
        if isinstance(exc, RuntimeError):
            print(str(exc), file=sys.stderr)
        print(
            "Local setup/service failed. Credentials and provider response withheld; check service health and volume consistency.",
            file=sys.stderr,
        )
        sys.exit(1)
