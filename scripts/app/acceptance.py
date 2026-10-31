"""Isolated real HTTP/provider checks. Never reset the operator's demo bookings."""

import os, subprocess, sys, time, uuid
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
import httpx, psycopg
from psycopg import sql

ROOT = Path(__file__).resolve().parents[2]
base = os.environ["DATABASE_URL"]
parts = urlsplit(base)
name = "sahyog_test_" + uuid.uuid4().hex[:12]
with psycopg.connect(base, autocommit=True) as db:
    db.execute(sql.SQL("create database {}").format(sql.Identifier(name)))
env = os.environ.copy()
env["DATABASE_URL"] = urlunsplit(parts._replace(path="/" + name))
env["ACCEPTANCE_API_URL"] = "http://127.0.0.1:8001"
server = None
try:
    seed = subprocess.run(
        [sys.executable, "-m", "api.app.seed"], cwd=ROOT, env=env, capture_output=True
    )
    if seed.returncode:
        raise SystemExit("Test database seed failed; details withheld.")
    server = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "api.app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8001",
            "--no-access-log",
        ],
        cwd=ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for _ in range(40):
        try:
            if (
                httpx.get(
                    env["ACCEPTANCE_API_URL"] + "/api/v1/health", timeout=1
                ).status_code
                == 200
            ):
                break
        except httpx.HTTPError:
            time.sleep(0.2)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "api/tests",
            "-q",
            "--tb=short",
            "--junitxml=docs/acceptance.xml",
        ],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
    )
    print(result.stdout)
    print(result.stderr if result.returncode else "")
finally:
    if server:
        server.terminate()
        server.wait(timeout=10)
    with psycopg.connect(base, autocommit=True) as db:
        db.execute(
            sql.SQL("drop database {} with (force)").format(sql.Identifier(name))
        )
sys.exit(result.returncode)
