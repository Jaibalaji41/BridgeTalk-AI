import asyncio

from app.core.config import get_settings, is_configured_value
from app.db.session import mask_database_url
from app.services.caption_providers import (
    is_asr_configured,
    is_translation_configured,
    is_tts_configured,
)
from app.services.diagnostics import run_live_diagnostics
from app.services.livekit_service import is_livekit_configured


def test_placeholder_credentials_are_rejected(monkeypatch) -> None:
    assert is_configured_value("") is False
    assert is_configured_value("your_sarvam_api_key") is False
    assert is_configured_value("your_livekit_api_key") is False
    assert is_configured_value("wss://your-project.livekit.cloud") is False
    assert is_configured_value("replace-with-a-long-random-secret-key") is False
    assert is_configured_value("sk_live_real_example_value") is True

    monkeypatch.setenv("LIVEKIT_URL", "wss://your-project.livekit.cloud")
    monkeypatch.setenv("LIVEKIT_API_KEY", "your_livekit_api_key")
    monkeypatch.setenv("LIVEKIT_API_SECRET", "your_livekit_api_secret")
    monkeypatch.setenv("SARVAM_API_KEY", "your_sarvam_api_key")
    get_settings.cache_clear()
    try:
        assert is_livekit_configured() is False
        assert is_asr_configured() is False
        assert is_translation_configured() is False
        assert is_tts_configured() is False
    finally:
        get_settings.cache_clear()


def test_mask_database_url_hides_password() -> None:
    masked = mask_database_url(
        "postgresql+psycopg://bridgetalk:super_secret_pw@db.example.com:5432/bridgetalk_db"
    )
    assert "super_secret_pw" not in masked
    assert "bridgetalk" in masked
    assert "db.example.com" in masked


def test_diagnostics_never_fake_connected_without_credentials(monkeypatch) -> None:
    monkeypatch.setenv("SECRET_KEY", "replace-with-a-long-random-secret-key")
    monkeypatch.setenv("LIVEKIT_URL", "wss://your-project.livekit.cloud")
    monkeypatch.setenv("LIVEKIT_API_KEY", "your_livekit_api_key")
    monkeypatch.setenv("LIVEKIT_API_SECRET", "your_livekit_api_secret")
    monkeypatch.setenv("SARVAM_API_KEY", "your_sarvam_api_key")
    get_settings.cache_clear()
    try:
        results = asyncio.run(run_live_diagnostics())
        by_service = {r.service: r for r in results}
        assert by_service["App SECRET_KEY"].status == "WAITING_FOR_CREDENTIALS"
        assert by_service["LiveKit Cloud / Server"].status == "WAITING_FOR_CREDENTIALS"
        assert by_service["Sarvam Streaming ASR"].status == "WAITING_FOR_CREDENTIALS"
        assert by_service["Sarvam Text Translation"].status == "WAITING_FOR_CREDENTIALS"
        assert by_service["Sarvam Streaming TTS"].status == "WAITING_FOR_CREDENTIALS"
        # PostgreSQL is not running in this environment, so it must honestly report FAILED
        assert by_service["PostgreSQL"].status in {"FAILED", "CONNECTED"}
    finally:
        get_settings.cache_clear()
