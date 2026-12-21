from fastapi.testclient import TestClient

from tests.conftest import create_user_with_token


def test_contacts_ownership_and_call_sessions(client: TestClient) -> None:
    alice = create_user_with_token(
        client, "alice@example.com", "alice_en", "Alice Chen", "en"
    )
    bob = create_user_with_token(
        client, "bob@example.com", "bob_kn", "Bob Gowda", "kn"
    )
    charlie = create_user_with_token(
        client, "charlie@example.com", "charlie_hi", "Charlie Verma", "hi"
    )

    headers_alice = {"Authorization": f"Bearer {alice['tokens']['access_token']}"}
    headers_charlie = {"Authorization": f"Bearer {charlie['tokens']['access_token']}"}

    # Alice adds Bob as a contact
    add_contact = client.post(
        "/api/v1/contacts",
        headers=headers_alice,
        json={
            "contact_user_id": bob["user"]["id"],
            "nickname": "Bob (Bengaluru)",
            "is_favorite": True,
        },
    )
    assert add_contact.status_code == 201
    contact_id = add_contact.json()["id"]

    # Charlie cannot read, modify, or delete Alice's contact
    assert (
        client.get(f"/api/v1/contacts/{contact_id}", headers=headers_charlie).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/contacts/{contact_id}",
            headers=headers_charlie,
            json={"nickname": "Hacked"},
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/api/v1/contacts/{contact_id}", headers=headers_charlie
        ).status_code
        == 403
    )

    # Alice initiates a call session with Bob
    call_resp = client.post(
        "/api/v1/calls",
        headers=headers_alice,
        json={
            "callee_id": bob["user"]["id"],
            "call_type": "video",
            "translation_mode": "captions_and_voice",
        },
    )
    assert call_resp.status_code == 201
    action_data = call_resp.json()
    call_data = action_data["call"]
    assert call_data["caller_language_code"] == "en"
    assert call_data["callee_language_code"] == "kn"
    assert call_data["status"] == "ringing"
    assert call_data["media_provider"] == "livekit"
    assert call_data["translation_status"] == "PENDING_INTEGRATION"
    assert call_data["livekit_room_name"].startswith("bt-")

    # Charlie cannot inspect or mutate Alice & Bob's call
    assert (
        client.get(f"/api/v1/calls/{call_data['id']}", headers=headers_charlie).status_code
        == 403
    )

    # Alice completes the call
    end_resp = client.patch(
        f"/api/v1/calls/{call_data['id']}",
        headers=headers_alice,
        json={"status": "completed", "duration_seconds": 145},
    )
    assert end_resp.status_code == 200
    assert end_resp.json()["status"] == "completed"
    assert end_resp.json()["duration_seconds"] == 145


def test_capabilities_honestly_report_pending_integrations(client: TestClient) -> None:
    resp = client.get("/api/v1/integrations/capabilities")
    assert resp.status_code == 200
    payload = resp.json()
    statuses = {item["name"]: item["status"] for item in payload["subsystems"]}
    assert statuses["Authentication & RBAC"] == "READY"
    assert "LiveKit Real-Time Voice & Video" in statuses
    assert statuses["Streaming Speech-to-Text (ASR)"] == "PENDING_INTEGRATION"
    assert statuses["Neural Machine Translation (MT)"] == "PENDING_INTEGRATION"
    assert statuses["Translated Voice Synthesis (TTS)"] == "PENDING_INTEGRATION"
