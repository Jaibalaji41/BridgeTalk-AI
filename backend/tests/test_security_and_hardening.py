import asyncio

from fastapi.testclient import TestClient
import httpx
import pytest

from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limiter
from app.services.caption_providers import (
    SarvamTranslationProvider,
    TranslationExecutionError,
)
from tests.conftest import create_user_with_token


def test_secret_key_env_compatibility(monkeypatch) -> None:
    monkeypatch.setenv("SECRET_KEY", "custom-prod-secret-key-at-least-32-chars")
    settings = Settings()
    assert settings.SECRET_KEY == "custom-prod-secret-key-at-least-32-chars"
    assert settings.JWT_SECRET_KEY == "custom-prod-secret-key-at-least-32-chars"


def test_rate_limiting_enforced_on_auth_endpoints(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMIT_AUTH_PER_MINUTE", "3")
    get_settings.cache_clear()
    rate_limiter.reset()

    try:
        for _ in range(3):
            resp = client.post(
                "/api/v1/auth/login",
                json={"email": "missing@example.com", "password": "wrong"},
            )
            assert resp.status_code == 401

        throttled = client.post(
            "/api/v1/auth/login",
            json={"email": "missing@example.com", "password": "wrong"},
        )
        assert throttled.status_code == 429
        assert "Retry-After" in throttled.headers
    finally:
        rate_limiter.reset()
        get_settings.cache_clear()


def test_block_unblock_report_and_call_type_switch(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setenv("LIVEKIT_URL", "wss://test.livekit.cloud")
    monkeypatch.setenv("LIVEKIT_API_KEY", "APITestKey123")
    monkeypatch.setenv("LIVEKIT_API_SECRET", "SuperSecretLiveKitSigningKeyAtLeast32Chars!")
    get_settings.cache_clear()
    try:
        alice = create_user_with_token(
            client, "sec_alice@example.com", "sec_alice", "Alice Safety", "ta"
        )
        bob = create_user_with_token(
            client, "sec_bob@example.com", "sec_bob", "Bob Safety", "hi"
        )
        headers_alice = {"Authorization": f"Bearer {alice['tokens']['access_token']}"}
        headers_bob = {"Authorization": f"Bearer {bob['tokens']['access_token']}"}

        # Bob reports Alice with also_block=True
        rep = client.post(
            "/api/v1/users/report",
            headers=headers_bob,
            json={
                "reported_user_id": alice["user"]["id"],
                "reason": "harassment",
                "details": "Test report workflow",
                "also_block": True,
            },
        )
        assert rep.status_code == 201
        assert rep.json()["status"] == "submitted"

        # Self-report rejected
        self_rep = client.post(
            "/api/v1/users/report",
            headers=headers_bob,
            json={"reported_user_id": bob["user"]["id"], "reason": "spam"},
        )
        assert self_rep.status_code == 400

        # Alice is now blocked from calling Bob
        blocked_call = client.post(
            "/api/v1/calls",
            headers=headers_alice,
            json={"callee_id": bob["user"]["id"], "call_type": "voice"},
        )
        assert blocked_call.status_code == 403

        # Bob unblocks Alice -> Alice can call Bob and upgrade voice -> video
        unblock = client.post(
            f"/api/v1/users/unblock/{alice['user']['id']}", headers=headers_bob
        )
        assert unblock.status_code == 200
        assert unblock.json()["is_blocked"] is False

        with client.websocket_connect(
            f"/api/v1/calls/ws?token={bob['tokens']['access_token']}"
        ) as ws_bob:
            assert ws_bob.receive_json()["event"] == "signaling.connected"

            call_resp = client.post(
                "/api/v1/calls",
                headers=headers_alice,
                json={"callee_id": bob["user"]["id"], "call_type": "voice"},
            )
            assert call_resp.status_code == 201
            call_id = call_resp.json()["call"]["id"]
            assert ws_bob.receive_json()["event"] == "call.incoming"

            assert (
                client.post(
                    f"/api/v1/calls/{call_id}/accept", headers=headers_bob
                ).status_code
                == 200
            )

            # Switch active voice call to video
            upgrade = client.post(
                f"/api/v1/calls/{call_id}/switch-type",
                headers=headers_alice,
                json={"call_type": "video"},
            )
            assert upgrade.status_code == 200
            assert upgrade.json()["call_type"] == "video"

            switched_evt = ws_bob.receive_json()
            assert switched_evt["event"] == "call.type_switched"
            assert switched_evt["data"]["call"]["call_type"] == "video"
    finally:
        get_settings.cache_clear()


def test_translation_provider_timeout_raises_explicit_error(monkeypatch) -> None:
    class TimeoutClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            raise httpx.ReadTimeout("Timed out")

    monkeypatch.setattr(httpx, "AsyncClient", TimeoutClient)
    provider = SarvamTranslationProvider(
        api_key="dummy", url="https://api.sarvam.ai/translate"
    )
    with pytest.raises(TranslationExecutionError, match="timed out"):
        asyncio.run(provider.translate("வணக்கம்", "ta", "hi"))
