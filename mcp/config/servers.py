"""Registry of every MCP server the clients can reach.

Add a server here once and every client (inspector, CLI, API, eval) picks it up.

- `domain` tells the router what the server is for.
- `roles` decides which signed-in roles get the server's tools at all. The
  server still checks every call; this just keeps irrelevant tools out of the
  model's context.
- `write_tools` are side-effecting tools that pause the graph for user approval.
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent

SERVERS: dict[str, dict] = {
    "booking": {
        "domain": "Find doctors by specialty or city, see open slots, book, cancel or list appointments.",
        "roles": {"patient", "frontdesk"},
        "write_tools": {"book_slot", "cancel_booking"},
        "transport": "streamable_http",
        "port_env": "BOOKING_PORT",
        "port": 8101,
        "script": "servers/booking_server.py",
    },
    "records": {
        "domain": "The patient's own medical documents, lab results, prescriptions and visit notes "
        "with page citations; saving a preparation note before a visit.",
        "roles": {"patient", "doctor"},
        "write_tools": {"save_prep_note"},
        "transport": "streamable_http",
        "port_env": "RECORDS_PORT",
        "port": 8102,
        "script": "servers/records_server.py",
    },
    "clinical": {
        "domain": "Doctor workspace: upcoming schedule, consultation transcripts, SOAP note drafts, "
        "medication reconciliation preview.",
        "roles": {"doctor"},
        "write_tools": set(),
        "transport": "streamable_http",
        "port_env": "CLINICAL_PORT",
        "port": 8103,
        "script": "servers/clinical_server.py",
    },
    "knowledge": {
        "domain": "General explanations of specialties, tests like HbA1c or TSH, and how to "
        "prepare for a visit. No patient data.",
        "roles": {"patient", "doctor", "frontdesk"},
        "write_tools": set(),
        "transport": "stdio",
        "script": "servers/knowledge_server.py",
    },
}


def port(name: str) -> int:
    cfg = SERVERS[name]
    return int(os.getenv(cfg["port_env"], cfg["port"]))


def url(name: str) -> str:
    host = os.getenv("MCP_CLIENT_HOST", "127.0.0.1")
    return os.getenv(f"{name.upper()}_MCP_URL", f"http://{host}:{port(name)}/mcp")


def servers_for_role(role: str) -> list[str]:
    return [n for n, cfg in SERVERS.items() if role in cfg["roles"]]


def write_tools() -> set[str]:
    return set().union(*(cfg["write_tools"] for cfg in SERVERS.values()))


def connections(token: str, names: list[str] | None = None) -> dict:
    """Connection dicts in the shape MultiServerMCPClient expects, carrying the user's token."""
    out = {}
    for name in names or list(SERVERS):
        cfg = SERVERS[name]
        if cfg["transport"] == "stdio":
            out[name] = {
                "transport": "stdio",
                "command": sys.executable,
                "args": [str(ROOT / cfg["script"])],
            }
        else:
            out[name] = {
                "transport": "streamable_http",
                "url": url(name),
                "headers": {"Authorization": f"Bearer {token}"},
            }
    return out
