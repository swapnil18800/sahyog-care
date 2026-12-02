"""SQLite store with synthetic Sahyog-style data. Every name and record is fictional.

The path comes from CARE_DB_PATH (default data/care.db). The database is created
and seeded on first use; delete the file to reset the demo. Slots are generated
relative to the seed date, for the next seven days.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
IST = ZoneInfo("Asia/Kolkata")

SCHEMA = """
create table if not exists patients(id text primary key, name text, city text);
create table if not exists doctors(
  id text primary key, name text, specialty text, city text, clinic text);
create table if not exists slots(
  id text primary key, doctor_id text references doctors(id), starts_at text,
  status text not null default 'open');
create table if not exists appointments(
  id text primary key, patient_id text, doctor_id text, slot_id text unique,
  status text not null, booked_by text, created_at text, prep_note text);
create table if not exists documents(
  id text primary key, patient_id text, title text, kind text, issued_on text);
create table if not exists pages(
  document_id text, page integer, text text, primary key(document_id, page));
create table if not exists encounters(
  id text primary key, appointment_id text, doctor_id text, patient_id text,
  transcript text);
create table if not exists audit(
  ts text, actor_id text, role text, action text, resource text, outcome text);
"""

PATIENTS = [
    ("pat-001", "Arjun Rao", "Pune"),
    ("pat-002", "Kavya Menon", "Pune"),
    ("pat-003", "Riya Sharma", "Hyderabad"),
]

DOCTORS = [
    ("doc-001", "Dr. Meera Iyer", "general_medicine", "Pune", "Sahyog Clinic Baner"),
    ("doc-002", "Dr. Rahul Desai", "cardiology", "Pune", "Sahyog Heart Centre Kothrud"),
    ("doc-003", "Dr. Ananya Reddy", "endocrinology", "Hyderabad", "Sahyog Clinic Gachibowli"),
    ("doc-004", "Dr. Vikram Shah", "dermatology", "Hyderabad", "Sahyog Skin Care Madhapur"),
    ("doc-005", "Dr. Sana Khan", "general_medicine", "Hyderabad", "Sahyog Clinic Gachibowli"),
]

DOCUMENTS = [
    ("docu-101", "pat-001", "Visit summary: diabetes review", "visit_summary", "2026-09-14"),
    ("docu-102", "pat-001", "Prescription: diabetes and blood pressure", "prescription", "2026-09-14"),
    ("docu-201", "pat-002", "Thyroid function report", "lab_report", "2026-10-02"),
    ("docu-301", "pat-003", "Dermatology visit note", "visit_summary", "2026-08-21"),
]

PAGES = [
    ("docu-101", 1, "Reason for visit: routine type 2 diabetes review. Patient reports good "
     "adherence to metformin and occasional evening fatigue. Blood pressure 132/84 mmHg."),
    ("docu-101", 2, "Results: HbA1c 7.4 percent, down from 8.1 percent in March. Fasting glucose "
     "138 mg/dL. Plan as stated: continue current medicines, walk 30 minutes daily, "
     "repeat HbA1c in three months."),
    ("docu-102", 1, "Metformin 500 mg twice daily after meals. Telmisartan 40 mg once daily "
     "in the morning. Review in three months."),
    ("docu-201", 1, "TSH 6.8 mIU/L (reference 0.4 to 4.0). Free T4 within reference range. "
     "Comment: mildly raised TSH, clinical correlation advised."),
    ("docu-301", 1, "Concern: itchy rash on forearms for three weeks. Findings as recorded: "
     "dry scaly patches. Plan as stated: fragrance-free moisturiser, follow up in four weeks."),
]

TRANSCRIPT_ENC_001 = """Subjective: Fatigue in the evenings for two weeks.
Subjective: Taking metformin regularly, missed two doses last week.
Objective: Blood pressure 130/82 mmHg, weight 78 kg.
Assessment: Diabetes control improving per recent HbA1c.
Plan: Continue metformin 500 mg twice daily.
Plan: Repeat HbA1c in three months and review fatigue."""


def db_path() -> Path:
    return Path(os.getenv("CARE_DB_PATH", ROOT / "data" / "care.db"))


def now_ist() -> datetime:
    return datetime.now(IST)


def _seed(db: sqlite3.Connection) -> None:
    db.executemany("insert into patients values(?,?,?)", PATIENTS)
    db.executemany("insert into doctors values(?,?,?,?,?)", DOCTORS)
    start = now_ist().replace(minute=0, second=0, microsecond=0)
    slots = []
    for doc_id, *_ in DOCTORS:
        for day in range(1, 8):
            date = start + timedelta(days=day)
            for hour in (10, 12, 16):
                when = date.replace(hour=hour)
                slots.append((f"slot-{doc_id[-3:]}-{day}-{hour}", doc_id, when.isoformat(), "open"))
    db.executemany("insert into slots values(?,?,?,?)", slots)
    # Arjun already has a confirmed visit with Dr. Meera tomorrow at 10:00.
    first = "slot-001-1-10"
    db.execute("update slots set status='booked' where id=?", (first,))
    db.execute(
        "insert into appointments values(?,?,?,?,?,?,?,?)",
        ("appt-001", "pat-001", "doc-001", first, "confirmed", "seed", start.isoformat(), None),
    )
    db.execute(
        "insert into encounters values(?,?,?,?,?)",
        ("enc-001", "appt-001", "doc-001", "pat-001", TRANSCRIPT_ENC_001),
    )
    db.executemany("insert into documents values(?,?,?,?,?)", DOCUMENTS)
    db.executemany("insert into pages values(?,?,?)", PAGES)


def init_db(path: Path | None = None) -> Path:
    path = path or db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = not path.exists()
    with sqlite3.connect(path) as db:
        db.execute("pragma journal_mode=wal")
        db.executescript(SCHEMA)
        if fresh:
            _seed(db)
    return path


@contextmanager
def connect():
    path = init_db()
    db = sqlite3.connect(path, timeout=10, isolation_level=None)
    db.row_factory = sqlite3.Row
    try:
        yield db
    finally:
        db.close()


@contextmanager
def transaction():
    """BEGIN IMMEDIATE gives one writer at a time across server processes."""
    with connect() as db:
        db.execute("begin immediate")
        try:
            yield db
            db.execute("commit")
        except Exception:
            db.execute("rollback")
            raise


def rows(cursor) -> list[dict]:
    return [dict(r) for r in cursor.fetchall()]
