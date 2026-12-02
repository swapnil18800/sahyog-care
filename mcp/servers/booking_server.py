"""Booking MCP server: doctor directory, live slots, book / cancel (streamable HTTP)."""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp.server.fastmcp import Context, FastMCP  # noqa: E402

from common.care import booking  # noqa: E402
from servers.auth import care_tool, current_actor, serve_http  # noqa: E402

mcp = FastMCP(
    "booking",
    instructions="Find Sahyog doctors and open slots, and book or cancel appointments. "
    "Booking and cancelling change real appointments; confirm with the user first.",
    stateless_http=True,
    json_response=True,
)


@mcp.tool()
@care_tool
def search_doctors(ctx: Context, specialty: str = "", city: str = ""):
    """Search the doctor directory. specialty: general_medicine, cardiology, endocrinology,
    dermatology (common words like 'heart' or 'skin' also work). city: Pune or Hyderabad."""
    return booking.search_doctors(current_actor(ctx), specialty or None, city or None)


@mcp.tool()
@care_tool
def list_slots(ctx: Context, doctor_id: str, days: int = 7):
    """List open appointment slots for a doctor over the next `days` days (max 7).
    Times are ISO 8601 in India Standard Time."""
    return booking.list_slots(current_actor(ctx), doctor_id, days)


@mcp.tool()
@care_tool
def book_slot(ctx: Context, slot_id: str, patient_id: str = ""):
    """Book a slot. Patients book for themselves (leave patient_id empty). Front desk
    must pass the patient_id. Side effect: creates a confirmed appointment."""
    return booking.book_slot(current_actor(ctx), slot_id, patient_id or None)


@mcp.tool()
@care_tool
def cancel_booking(ctx: Context, appointment_id: str):
    """Cancel a confirmed appointment and release its slot. Side effect."""
    return booking.cancel_booking(current_actor(ctx), appointment_id)


@mcp.tool()
@care_tool
def my_appointments(ctx: Context, patient_id: str = ""):
    """List a patient's appointments (past, upcoming and cancelled). Front desk passes patient_id."""
    return booking.my_appointments(current_actor(ctx), patient_id or None)


@mcp.resource("booking://specialties")
def specialties() -> str:
    """Specialties and cities this clinic network covers."""
    return json.dumps({"specialties": booking.SPECIALTIES, "cities": booking.CITIES})


@mcp.prompt()
def reschedule(appointment_id: str) -> str:
    """Template for moving an appointment to another time with the same doctor."""
    return (f"Help me move appointment {appointment_id} to another time with the same doctor. "
            "Show open slots first and confirm before cancelling or booking anything.")


if __name__ == "__main__":
    serve_http(mcp, int(os.getenv("BOOKING_PORT", "8101")))
