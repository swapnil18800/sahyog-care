"""The LangGraph supervisor against live MCP servers, with scripted models."""

from langchain_core.messages import ToolMessage

from agents.session import HubSession
from common.db import connect
from tests.fakes import ScriptedModel, call


def appointment_count(patient_id, doctor_id):
    with connect() as db:
        return db.execute("select count(*) from appointments where patient_id=? and doctor_id=? "
                          "and status='confirmed'", (patient_id, doctor_id)).fetchone()[0]


async def test_booking_pauses_for_approval_then_books(servers):
    router = ScriptedModel(script=["booking"])
    agent = ScriptedModel(script=[
        call("search_doctors", {"specialty": "dermatology", "city": "Hyderabad"}),
        call("list_slots", {"doctor_id": "doc-004"}),
        call("book_slot", {"slot_id": "slot-004-2-10"}),
        "Booked with Dr. Vikram Shah.",
    ])
    async with HubSession("demo-riya", model=agent, router_model=router) as hub:
        turn = await hub.send("Book a dermatologist in Hyderabad", "t-book")
        assert turn.pending == {"type": "approval", "tool": "book_slot",
                                "args": {"slot_id": "slot-004-2-10"}}
        assert appointment_count("pat-003", "doc-004") == 0  # nothing happens before approval

        turn = await hub.resume("t-book", approve=True)
        assert turn.reply == "Booked with Dr. Vikram Shah."
        assert turn.tools == ["search_doctors", "list_slots", "book_slot"]
        assert turn.route == "booking" and turn.tool_errors == []
    assert appointment_count("pat-003", "doc-004") == 1
    assert len(agent.seen) == 4  # resuming does not re-run earlier model calls


async def test_declined_write_changes_nothing(servers):
    def after_decline(messages):
        last = messages[-1]
        assert isinstance(last, ToolMessage) and "declined" in last.content
        return "Okay, I left your appointment as it is."

    agent = ScriptedModel(script=[call("cancel_booking", {"appointment_id": "appt-001"}), after_decline])
    async with HubSession("demo-arjun", model=agent, router_model=ScriptedModel(script=["booking"])) as hub:
        turn = await hub.send("Cancel appt-001", "t-decline")
        assert turn.pending["tool"] == "cancel_booking"
        turn = await hub.resume("t-decline", approve=False)
        assert "left your appointment" in turn.reply
    with connect() as db:
        assert db.execute("select status from appointments where id='appt-001'").fetchone()[0] == "confirmed"


async def test_emergency_stops_before_any_model_call(servers):
    agent, router = ScriptedModel(), ScriptedModel()
    async with HubSession("demo-arjun", model=agent, router_model=router) as hub:
        turn = await hub.send("I have crushing chest pain and can't breathe", "t-emerg")
    assert turn.verdict == "emergency" and "112" in turn.reply
    assert agent.seen == [] and router.seen == [] and turn.tools == []


async def test_unclear_router_answer_falls_back_to_first_allowed_server(servers):
    agent = ScriptedModel(script=["Here is what I can do."])
    async with HubSession("demo-arjun", model=agent,
                          router_model=ScriptedModel(script=["I am not sure!"])) as hub:
        turn = await hub.send("hello", "t-fallback")
    assert turn.route == "booking"


async def test_roles_only_see_their_servers(servers):
    async with HubSession("demo-frontdesk", model=ScriptedModel()) as hub:
        assert set(hub.tools_by_server) == {"booking", "knowledge"}
    async with HubSession("demo-dr-meera", model=ScriptedModel()) as hub:
        assert set(hub.tools_by_server) == {"records", "clinical", "knowledge"}


async def test_records_answer_and_clean_history_across_turns(servers):
    agent = ScriptedModel(script=[
        call("search_records", {"question": "HbA1c"}),
        "Your HbA1c was 7.4 percent (docu-101, page 2).",
        "You're welcome.",
    ])
    router = ScriptedModel(script=["records", "knowledge"])
    async with HubSession("demo-arjun", model=agent, router_model=router) as hub:
        first = await hub.send("What was my HbA1c?", "t-multi")
        assert "7.4" in first.reply and first.tools == ["search_records"]
        await hub.send("thanks", "t-multi")
    # The second specialist sees prior user turns and final replies, but no tool traffic.
    second_prompt = agent.seen[-1]
    assert not any(isinstance(m, ToolMessage) for m in second_prompt)
    assert any("7.4" in str(m.content) for m in second_prompt)


async def test_stdio_knowledge_server_through_the_graph(servers):
    agent = ScriptedModel(script=[call("specialty_info", {"specialty": "endocrinology"}),
                                  "Endocrinologists treat diabetes and thyroid conditions."])
    async with HubSession("demo-riya", model=agent,
                          router_model=ScriptedModel(script=["knowledge"])) as hub:
        turn = await hub.send("What does an endocrinologist do?", "t-kb")
    assert turn.route == "knowledge" and turn.tools == ["specialty_info"] and not turn.tool_errors
