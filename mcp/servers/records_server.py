"""Records MCP server: documents, cited page search, preparation notes (streamable HTTP)."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp.server.fastmcp import Context, FastMCP  # noqa: E402

from common.care import records  # noqa: E402
from servers.auth import care_tool, current_actor, serve_http  # noqa: E402

mcp = FastMCP(
    "records",
    instructions="Read a patient's own documents with page citations. Never interpret results "
    "or give medical advice; quote the record and suggest discussing it with the doctor.",
    stateless_http=True,
    json_response=True,
)


@mcp.tool()
@care_tool
def list_documents(ctx: Context, patient_id: str = ""):
    """List documents in a patient's record. Patients leave patient_id empty; doctors pass it."""
    return records.list_documents(current_actor(ctx), patient_id or None)


@mcp.tool()
@care_tool
def get_page(ctx: Context, document_id: str, page: int = 1):
    """Return the exact text of one page of a document."""
    return records.get_page(current_actor(ctx), document_id, page)


@mcp.tool()
@care_tool
def search_records(ctx: Context, question: str, patient_id: str = ""):
    """Find up to three cited page excerpts relevant to a question about the patient's records.
    Answer only from the returned quotes."""
    return records.search_records(current_actor(ctx), question, patient_id or None)


@mcp.tool()
@care_tool
def save_prep_note(ctx: Context, appointment_id: str, note: str):
    """Save the patient's preparation note on an upcoming appointment (visible to the
    patient and the assigned doctor). Side effect: replaces any earlier note."""
    return records.save_prep_note(current_actor(ctx), appointment_id, note)


if __name__ == "__main__":
    serve_http(mcp, int(os.getenv("RECORDS_PORT", "8102")))
