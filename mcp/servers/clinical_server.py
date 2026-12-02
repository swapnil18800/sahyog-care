"""Clinical MCP server (doctor role only): schedule, encounters, SOAP drafts (streamable HTTP)."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp.server.fastmcp import Context, FastMCP  # noqa: E402

from common.care import clinical  # noqa: E402
from servers.auth import care_tool, current_actor, serve_http  # noqa: E402

mcp = FastMCP(
    "clinical",
    instructions="Doctor workspace. Drafts are unsigned and transcript-grounded; never present "
    "them as approved, and never release medication instructions to patients.",
    stateless_http=True,
    json_response=True,
)


@mcp.tool()
@care_tool
def upcoming_schedule(ctx: Context):
    """The signed-in doctor's confirmed appointments, with encounter ids and prep-note flags."""
    return clinical.upcoming_schedule(current_actor(ctx))


@mcp.tool()
@care_tool
def get_encounter(ctx: Context, encounter_id: str):
    """Consultation transcript and the patient's preparation note for an assigned encounter."""
    return clinical.get_encounter(current_actor(ctx), encounter_id)


@mcp.tool()
@care_tool
def draft_soap(ctx: Context, encounter_id: str):
    """Build an unsigned SOAP draft whose every line is quoted from the transcript."""
    return clinical.draft_soap(current_actor(ctx), encounter_id)


@mcp.tool()
@care_tool
def medication_preview(ctx: Context, encounter_id: str):
    """Prescriptions on file next to medicines mentioned in the consultation, for the doctor to
    reconcile. Never patient-visible and never an order."""
    return clinical.medication_preview(current_actor(ctx), encounter_id)


if __name__ == "__main__":
    serve_http(mcp, int(os.getenv("CLINICAL_PORT", "8103")))
