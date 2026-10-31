"""Read process settings only. Agents must never inspect environment files."""

import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def utc_now():
    return datetime.now(timezone.utc)


DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:54322/postgres"
)
SUPABASE_URL = os.environ.get("SUPABASE_URL", "http://127.0.0.1:54321")
SUPABASE_PUBLISHABLE_KEY = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "")
STORAGE_ROOT = Path(
    os.environ.get("PRIVATE_STORAGE_ROOT", str(ROOT / "tmp/private-storage"))
)
STORAGE_BACKEND = os.environ.get("STORAGE_BACKEND", "local")
STORAGE_BUCKET = os.environ.get("STORAGE_BUCKET", "sahyog-private")
SUPABASE_SECRET_KEY = os.environ.get("SUPABASE_SECRET_KEY", "")
