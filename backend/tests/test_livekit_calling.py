from datetime import datetime, timedelta, timezone
import uuid

from fastapi.testclient import TestClient
import jwt
import pytest
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.call import CallSession
from tests.conftest import create_user_with_token


@pytest.fixture()
def livekit_env(monkeypatch):
    monkeypatch.setenv("LIVEKIT_URL", "wss://test.livekit.cloud")
    monkeypatch.setenv("LIVEKIT_API_KEY", "APITestKey123")
    monkeypatch.setenv("LIVEKIT_API_SECRET", "SuperSecretLiveKitSigningKeyAtLeast32Chars!")
    monkeypatch.setenv("LIVEKIT_TOKEN_TTL_SECONDS", "600")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_livekit_call_lifecycle_tokens_and_authorization(
    client: TestClient, livekit_env
) -> None:
    caller = create_user_with_token(
        client, "caller_lk@example.com", "caller_lk", "Caller One", "ta"
    )
    callee = create_user_with_token(
        client, "callee_lk@example.com", "callee_lk", "Callee Two", "hi"
    )
    intruder = create_user_with_token(
        client, "intruder_lk@example.com", "intruder_lk", "Intruder Three", "en"
    )

    headers_caller = {"Authorization": f"Bearer {caller['tokens']['access_token']}"}
    headers_callee = {"Authorization": f"Bearer {callee['tokens']['access_token']}"}
    headers_intruder = {
        "Authorization": f"Bearer {intruder['tokens']['access_token']}"
    }

    # Register push token for callee
    push_resp = client.post(
        "/api/v1/users/me/push-token",
        headers=headers_callee,
        json={
            "expo_push_token": "ExponentPushToken[test-android-device-001]",
            "platform": "android",
        },
    )
    assert push_resp.status_code == 200
    assert push_resp.json()["registered"] is True

    # Caller initiates call -> receives short-lived LiveKit token
    create_resp = client.post(
        "/api/v1/calls",
        headers=headers_caller,
        json={"callee_id": callee["user"]["id"], "call_type": "video"},
    )
    assert create_resp.status_code == 201, create_resp.text
    created = create_resp.json()
    call_id = created["call"]["id"]
    room_name = created["call"]["livekit_room_name"]
    assert created["call"]["status"] == "ringing"
    assert created["livekit"]["server_url"] == "wss://test.livekit.cloud"
    assert created["livekit"]["room_name"] == room_name
    assert created["livekit"]["expires_in"] == 600

    # Verify LiveKit JWT claims
    decoded_caller = jwt.decode(
        created["livekit"]["token"],
        "SuperSecretLiveKitSigningKeyAtLeast32Chars!",
        algorithms=["HS256"],
    )
    assert decoded_caller["sub"] == caller["user"]["id"]
    assert decoded_caller["video"]["room"] == room_name
    assert decoded_caller["video"]["roomJoin"] is True

    # Intruder cannot accept, reject, cancel, or mint a LiveKit token
    assert (
        client.post(f"/api/v1/calls/{call_id}/accept", headers=headers_intruder).status_code
        == 403
    )
    assert (
        client.post(f"/api/v1/calls/{call_id}/token", headers=headers_intruder).status_code
        == 403
    )

    # Caller cannot accept their own outgoing call
    assert (
        client.post(f"/api/v1/calls/{call_id}/accept", headers=headers_caller).status_code
        == 403
    )

    # Callee sees pending incoming call
    pending = client.get("/api/v1/calls/incoming/pending", headers=headers_callee)
    assert pending.status_code == 200
    assert any(c["id"] == call_id for c in pending.json())

    # Callee accepts -> status becomes active and receives LiveKit token
    accept_resp = client.post(
        f"/api/v1/calls/{call_id}/accept", headers=headers_callee
    )
    assert accept_resp.status_code == 200
    accepted = accept_resp.json()
    assert accepted["call"]["status"] == "active"
    assert accepted["livekit"]["participant_identity"] == callee["user"]["id"]
    assert accepted["livekit"]["room_name"] == room_name

    # Both participants can request a fresh LiveKit token on reconnect
    reconn_resp = client.post(
        f"/api/v1/calls/{call_id}/token", headers=headers_caller
    )
    assert reconn_resp.status_code == 200
    assert reconn_resp.json()["room_name"] == room_name

    # End call -> transitions to completed with duration
    end_resp = client.post(
        f"/api/v1/calls/{call_id}/end",
        headers=headers_callee,
        json={"duration_seconds": 92},
    )
    assert end_resp.status_code == 200
    assert end_resp.json()["status"] == "completed"
    assert end_resp.json()["duration_seconds"] == 92

    # Ended call cannot mint new LiveKit join tokens
    ended_token = client.post(
        f"/api/v1/calls/{call_id}/token", headers=headers_caller
    )
    assert ended_token.status_code == 409


def test_reject_cancel_timeout_and_missing_livekit_config(
    client: TestClient, db_session: Session
) -> None:
    get_settings.cache_clear()
    alice = create_user_with_token(
        client, "a2@example.com", "a2_user", "Alice Two", "en"
    )
    bob = create_user_with_token(
        client, "b2@example.com", "b2_user", "Bob Two", "ml"
    )
    headers_alice = {"Authorization": f"Bearer {alice['tokens']['access_token']}"}
    headers_bob = {"Authorization": f"Bearer {bob['tokens']['access_token']}"}

    # Without LIVEKIT_* env vars, creating a call still creates signaling record with livekit=None,
    # and requesting /token explicitly returns 503 (never fakes a token)
    c1 = client.post(
        "/api/v1/calls",
        headers=headers_alice,
        json={"callee_id": bob["user"]["id"], "call_type": "voice"},
    )
    assert c1.status_code == 201
    c1_id = c1.json()["call"]["id"]
    assert c1.json()["livekit"] is None
    assert c1.json()["call"]["integration_status"] == "LIVEKIT_UNCONFIGURED"

    tok_resp = client.post(f"/api/v1/calls/{c1_id}/token", headers=headers_alice)
    assert tok_resp.status_code == 503

    # Bob rejects c1
    rej = client.post(f"/api/v1/calls/{c1_id}/reject", headers=headers_bob)
    assert rej.status_code == 200
    assert rej.json()["status"] == "declined"
    assert rej.json()["ended_reason"] == "rejected"

    # Alice creates c2 and cancels before Bob answers
    c2 = client.post(
        "/api/v1/calls",
        headers=headers_alice,
        json={"callee_id": bob["user"]["id"], "call_type": "voice"},
    )
    c2_id = c2.json()["call"]["id"]
    can = client.post(f"/api/v1/calls/{c2_id}/cancel", headers=headers_alice)
    assert can.status_code == 200
    assert can.json()["status"] == "cancelled"

    # Expired ringing call transitions to missed
    c3 = client.post(
        "/api/v1/calls",
        headers=headers_alice,
        json={"callee_id": bob["user"]["id"], "call_type": "video"},
    )
    c3_id = uuid.UUID(c3.json()["call"]["id"])
    row = db_session.get(CallSession, c3_id)
    assert row is not None
    row.ring_expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)
    db_session.add(row)
    db_session.commit()

    # Pending incoming check expires c3 to missed
    pending = client.get("/api/v1/calls/incoming/pending", headers=headers_bob)
    assert pending.status_code == 200
    assert all(item["id"] != str(c3_id) for item in pending.json())

    detail = client.get(f"/api/v1/calls/{c3_id}", headers=headers_alice)
    assert detail.status_code == 200
    assert detail.json()["status"] == "missed"
    assert detail.json()["ended_reason"] == "timeout_missed"


def test_websocket_signaling_delivers_incoming_and_accept_events(
    client: TestClient, livekit_env
) -> None:
    caller = create_user_with_token(
        client, "ws_caller@example.com", "ws_caller", "WS Caller", "en"
    )
    callee = create_user_with_token(
        client, "ws_callee@example.com", "ws_callee", "WS Callee", "te"
    )
    caller_token = caller["tokens"]["access_token"]
    callee_token = callee["tokens"]["access_token"]

    with client.websocket_connect(f"/api/v1/calls/ws?token={callee_token}") as ws_callee:
        connected = ws_callee.receive_json()
        assert connected["event"] == "signaling.connected"

        with client.websocket_connect(f"/api/v1/calls/ws?token={caller_token}") as ws_caller:
            assert ws_caller.receive_json()["event"] == "signaling.connected"

            create_resp = client.post(
                "/api/v1/calls",
                headers={"Authorization": f"Bearer {caller_token}"},
                json={"callee_id": callee["user"]["id"], "call_type": "video"},
            )
            assert create_resp.status_code == 201
            call_id = create_resp.json()["call"]["id"]

            incoming_evt = ws_callee.receive_json()
            assert incoming_evt["event"] == "call.incoming"
            assert incoming_evt["data"]["call"]["id"] == call_id

            accept_resp = client.post(
                f"/api/v1/calls/{call_id}/accept",
                headers={"Authorization": f"Bearer {callee_token}"},
            )
            assert accept_resp.status_code == 200

            accepted_evt = ws_caller.receive_json()
            assert accepted_evt["event"] == "call.accepted"
            assert accepted_evt["data"]["call"]["id"] == call_id
