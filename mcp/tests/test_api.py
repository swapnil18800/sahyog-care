"""The FastAPI client: auth, the approval round trip and thread ownership."""

import pytest
from fastapi.testclient import TestClient

import clients.api as api
from agents.session import HubSession
from tests.fakes import ScriptedModel, call


@pytest.fixture
def client(servers, monkeypatch):
    scripts = {
        "demo-kavya": (["booking"], [call("book_slot", {"slot_id": "slot-002-5-16"}), "Booked."]),
        "demo-arjun": (["booking"], ["Hi Arjun."]),
    }

    def fake_session(token, **kwargs):
        router, agent = scripts[token]
        return HubSession(token, model=ScriptedModel(script=list(agent)),
                          router_model=ScriptedModel(script=list(router)), **kwargs)

    monkeypatch.setattr(api, "HubSession", fake_session)
    api._sessions.clear()
    api._thread_owner.clear()
    with TestClient(api.app) as c:
        yield c


def test_requires_a_valid_token(client):
    assert client.post("/chat", json={"message": "hi"}).status_code == 401
    assert client.post("/chat", json={"message": "hi"},
                       headers={"Authorization": "Bearer nope"}).status_code == 401


def test_approval_round_trip(client):
    auth = {"Authorization": "Bearer demo-kavya"}
    first = client.post("/chat", json={"message": "book Dr Desai", "thread_id": "k1"}, headers=auth).json()
    assert first["pending"]["tool"] == "book_slot" and first["reply"] == ""
    done = client.post("/chat/resume", json={"thread_id": "k1", "approve": True}, headers=auth).json()
    assert done["reply"] == "Booked." and done["pending"] is None


def test_threads_cannot_be_used_by_another_user(client):
    client.post("/chat", json={"message": "book", "thread_id": "shared"},
                headers={"Authorization": "Bearer demo-kavya"})
    r = client.post("/chat/resume", json={"thread_id": "shared", "approve": True},
                    headers={"Authorization": "Bearer demo-arjun"})
    assert r.status_code == 403
