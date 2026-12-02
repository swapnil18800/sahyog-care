"""Bearer token -> actor resolution, shared by every MCP server and the agent host.

Demo tokens stand in for Supabase JWTs. In Sahyog Care, replace `resolve()` with
provider verification plus the `care.actors` lookup; nothing else has to change,
because every service receives the resolved Actor and never trusts IDs sent by
the model or the browser.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class Actor:
    id: str
    role: str  # patient | doctor | frontdesk
    name: str
    patient_id: str | None = None
    doctor_id: str | None = None
    assigned_patients: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict:
        return asdict(self)


DEMO_ACTORS: dict[str, Actor] = {
    "demo-arjun": Actor("usr-arjun", "patient", "Arjun Rao", patient_id="pat-001"),
    "demo-kavya": Actor("usr-kavya", "patient", "Kavya Menon", patient_id="pat-002"),
    "demo-riya": Actor("usr-riya", "patient", "Riya Sharma", patient_id="pat-003"),
    "demo-dr-meera": Actor("usr-meera", "doctor", "Dr. Meera Iyer", doctor_id="doc-001"),
    "demo-dr-ananya": Actor("usr-ananya", "doctor", "Dr. Ananya Reddy", doctor_id="doc-003"),
    "demo-frontdesk": Actor(
        "usr-fd1", "frontdesk", "Pune front desk", assigned_patients=("pat-001", "pat-002")
    ),
}

# Short names for the CLI and eval: --as arjun -> demo-arjun
ALIASES = {
    "arjun": "demo-arjun",
    "kavya": "demo-kavya",
    "riya": "demo-riya",
    "meera": "demo-dr-meera",
    "ananya": "demo-dr-ananya",
    "frontdesk": "demo-frontdesk",
}


def resolve(token: str | None) -> Actor | None:
    if not token:
        return None
    token = token.removeprefix("Bearer ").strip()
    return DEMO_ACTORS.get(token)


def token_for(alias: str) -> str:
    return ALIASES.get(alias, alias)
