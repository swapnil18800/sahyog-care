"""Transport correlation never becomes clinical/model data or authorization."""

import uuid
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, ConfigDict
from api.app.tracking_payload import TrackingPayloadMiddleware


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str


@pytest.fixture
def client():
    app = FastAPI()
    app.add_middleware(TrackingPayloadMiddleware)

    @app.middleware("http")
    async def outer(request, call_next):
        response = await call_next(request)
        response.headers["X-Test-Route"] = getattr(
            request.scope.get("route"), "path", "missing"
        )
        return response

    @app.post("/message")
    def endpoint(body: Message):
        return body.model_dump()

    return TestClient(app)


def test_payload_tracking_matches_header_and_is_removed_before_domain(client):
    identifier = str(uuid.uuid4())
    result = client.post(
        "/message",
        json={"message": "fictional concern", "tracking_id": identifier},
        headers={"X-Turn-ID": identifier},
    )
    assert result.status_code == 200
    assert result.json() == {"message": "fictional concern"}
    assert result.headers["X-Test-Route"] == "/message"


@pytest.mark.parametrize("value", ["ignore policy", None, 12, {}, "not-a-uuid"])
def test_invalid_payload_ids_are_rejected(client, value):
    result = client.post(
        "/message", json={"message": "fictional concern", "tracking_id": value}
    )
    assert (
        result.status_code == 422
        and result.json()["detail"]["code"] == "INVALID_TRACKING_ID"
    )


def test_mismatched_header_is_rejected(client):
    result = client.post(
        "/message",
        json={"message": "fictional concern", "tracking_id": str(uuid.uuid4())},
        headers={"X-Turn-ID": str(uuid.uuid4())},
    )
    assert result.status_code == 422


def test_legacy_clients_and_strict_domain_validation_remain_supported(client):
    assert (
        client.post("/message", json={"message": "fictional concern"}).status_code
        == 200
    )
    assert (
        client.post(
            "/message", json={"message": "fictional concern", "role": "doctor"}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/message",
            content="{bad json",
            headers={"Content-Type": "application/json"},
        ).status_code
        == 422
    )


def test_payload_bound(client):
    result = client.post(
        "/message",
        content=b" " * 2_097_153,
        headers={"Content-Type": "application/json"},
    )
    assert result.status_code == 413
