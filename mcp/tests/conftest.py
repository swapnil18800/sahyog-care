import os
import tempfile
from pathlib import Path

# Isolate everything before any project module reads the environment.
_TMP = Path(tempfile.mkdtemp(prefix="hub-test-"))
os.environ.update({
    "CARE_DB_PATH": str(_TMP / "care.db"),
    "BOOKING_PORT": "18301",
    "RECORDS_PORT": "18302",
    "CLINICAL_PORT": "18303",
})
# Import modules that call load_dotenv() first, so a local .env cannot re-add the keys below.
import common.llm  # noqa: E402,F401
import config.servers  # noqa: E402,F401

for key in ("OPENROUTER_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "DEEPSEEK_API_KEY",
            "GOOGLE_API_KEY", "LLM_API_KEY", "LLM_MODEL", "LLM_ROUTER_MODEL", "LLM_BASE_URL"):
    os.environ.pop(key, None)
os.environ["LANGSMITH_TRACING"] = "false"

import pytest  # noqa: E402

from scripts.run_servers import launch  # noqa: E402


@pytest.fixture(scope="session")
def servers():
    with launch() as ports:
        yield ports
