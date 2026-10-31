"""Local operator launcher. Captures provider secrets in memory, never prints them.
Does not read .env files. Run only against the local Supabase stack.
"""

import argparse, getpass, json, os, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def local_settings():
    result = subprocess.run(
        ["supabase", "status", "-o", "json"], cwd=ROOT, capture_output=True, text=True
    )
    if result.returncode:
        raise SystemExit(
            "Local Supabase is not ready. Run supabase start first. No credentials printed."
        )
    s = json.loads(result.stdout)
    if not s["API_URL"].startswith("http://127.0.0.1:"):
        raise SystemExit("Local services only")
    return s


def environment():
    s = local_settings()
    e = os.environ.copy()
    e.update(
        DATABASE_URL=s["DB_URL"],
        SUPABASE_URL=s["API_URL"],
        SUPABASE_PUBLISHABLE_KEY=s.get("PUBLISHABLE_KEY", s["ANON_KEY"]),
        SUPABASE_SECRET_KEY=s.get("SECRET_KEY", s["SERVICE_ROLE_KEY"]),
        NEXT_PUBLIC_SUPABASE_URL=s["API_URL"],
        NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=s.get("PUBLISHABLE_KEY", s["ANON_KEY"]),
    )
    return e


def provision(actor_id, email, password):
    import httpx
    from psycopg.rows import dict_row
    import psycopg

    s = local_settings()
    secret = s.get("SECRET_KEY", s["SERVICE_ROLE_KEY"])
    headers = {"apikey": secret, "Authorization": "Bearer " + secret}
    url = s["API_URL"] + "/auth/v1/admin/users"
    users = (
        httpx.get(url, headers=headers, params={"per_page": 1000}, timeout=15)
        .json()
        .get("users", [])
    )
    old = next((u for u in users if u["email"] == email), None)
    with psycopg.connect(s["DB_URL"], row_factory=dict_row) as db:
        mapped = db.execute(
            "select subject from care.actors where id=%s", (actor_id,)
        ).fetchone()
        if not mapped:
            raise SystemExit("Unknown application actor")
        if (
            old
            and str(mapped["subject"]) != old["id"]
            and not old.get("app_metadata", {}).get("sahyog_operator")
        ):
            raise SystemExit(
                "Email already registered publicly; cannot reassign it to an operator role"
            )
    r = (
        httpx.put(
            url + "/" + old["id"],
            headers=headers,
            json={"password": password, "email_confirm": True},
            timeout=15,
        )
        if old
        else httpx.post(
            url,
            headers=headers,
            json={
                "email": email,
                "password": password,
                "email_confirm": True,
                "app_metadata": {"sahyog_operator": True},
            },
            timeout=15,
        )
    )
    if r.status_code >= 300:
        raise SystemExit("Provider account setup failed. No response body printed.")
    with psycopg.connect(s["DB_URL"], row_factory=dict_row) as db:
        if not db.execute(
            "select id from care.actors where id=%s", (actor_id,)
        ).fetchone():
            raise SystemExit("Unknown application actor")
        db.execute(
            "update care.actors set subject=%s where id=%s", (r.json()["id"], actor_id)
        )
    return r.json()["id"]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument(
        "command",
        choices=[
            "seed",
            "api",
            "web",
            "worker",
            "provision",
            "check",
            "acceptance",
            "studio",
            "start",
            "restart",
        ],
    )
    p.add_argument("--actor")
    p.add_argument("--email")
    args = p.parse_args()
    if args.command in {"start", "restart"}:
        if args.command == "restart":
            subprocess.run(["supabase", "stop"], cwd=ROOT, capture_output=True)
        # Suppress Supabase CLI's credential-bearing startup summary.
        r = subprocess.run(
            [
                "supabase",
                "start",
                "-x",
                "imgproxy,edge-runtime,logflare,vector,supavisor,realtime",
            ],
            cwd=ROOT,
            capture_output=True,
        )
        print(
            "Local Supabase ready."
            if r.returncode == 0
            else "Supabase start failed; check Docker availability. Output withheld because it may contain credentials."
        )
        sys.exit(r.returncode)
    if args.command == "provision":
        if not args.actor or not args.email:
            raise SystemExit("--actor and --email required")
        password = getpass.getpass("Account password (not stored or printed): ")
        provision(args.actor, args.email, password)
        print("Account provisioned and subject mapped.")
        sys.exit()
    env = environment()
    commands = {
        "seed": [sys.executable, "-m", "api.app.seed"],
        "api": [
            sys.executable,
            "-m",
            "uvicorn",
            "api.app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
            "--no-access-log",
        ],
        "worker": [sys.executable, "-m", "api.app.worker"],
        "web": ["npm", "run", "dev"],
        "check": [sys.executable, "scripts/app/acceptance.py"],
        "acceptance": [sys.executable, "scripts/app/acceptance.py"],
    }
    if args.command not in commands:
        raise SystemExit("Use start to include local Studio")
    try:
        sys.exit(
            subprocess.call(
                commands[args.command],
                cwd=ROOT / "web" if args.command == "web" else ROOT,
                env=env,
            )
        )
    except KeyboardInterrupt:
        sys.exit(130)
