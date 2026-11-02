"""Start the internal proxy without ever emitting request/provider error text.

Proxy stdout/stderr are intentionally discarded: third-party error logging can
contain prompts even with message callbacks disabled. App metadata spans and the
PostgreSQL AI ledger are the supported diagnostics, not LiteLLM content logs.
"""

import json
import os
from pathlib import Path

values = json.loads(Path("/runtime/secrets.json").read_text())
os.environ["LITELLM_MASTER_KEY"] = values["litellm_proxy_key"]
os.environ["DATABASE_URL"] = (
    "postgresql://litellm_runtime:"
    + values["litellm_db_password"]
    + "@db:5432/sahyog_litellm"
)
os.environ["UI_USERNAME"] = "admin"
os.environ["UI_PASSWORD"] = values["litellm_ui_password"]
os.environ["LITELLM_SALT_KEY"] = values["litellm_salt_key"]
os.environ.update(
    {
        "LITELLM_TELEMETRY": "False",
        "DO_NOT_TRACK": "1",
        "LITELLM_LOG": "CRITICAL",
        "LITELLM_DROP_PARAMS": "False",
    }
)
null = os.open(os.devnull, os.O_WRONLY)
os.dup2(null, 1)
os.dup2(null, 2)
os.close(null)
os.execvp(
    "litellm",
    [
        "litellm",
        "--config",
        "/etc/litellm/config.yaml",
        "--host",
        "0.0.0.0",
        "--port",
        "4000",
        "--num_workers",
        "1",
    ],
)
