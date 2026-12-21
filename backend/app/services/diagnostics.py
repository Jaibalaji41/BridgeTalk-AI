"""
Safe live connectivity diagnostics for BridgeTalk AI external integrations.

Rules:
- Uses real network/DB calls ONLY when genuine (non-placeholder) credentials exist.
- Never prints or logs secret keys or database passwords.
- Never fakes CONNECTED status when credentials are missing or unreachable.
"""

import asyncio
from dataclasses import asdict, dataclass
import time
from typing import Literal

from sqlalchemy import text

from app.core.config import get_settings, is_configured_value
from app.db.session import SessionLocal, check_database_connection, mask_database_url
from app.services.caption_providers import (
    BCP47_LOCALE_MAP,
    create_asr_session,
    create_translation_provider,
    create_tts_provider,
    is_asr_configured,
    is_translation_configured,
    is_tts_configured,
)
from app.services.livekit_service import is_livekit_configured, verify_livekit_connection

CheckStatus = Literal[
    "CONNECTED",
    "WAITING_FOR_CREDENTIALS",
    "FAILED",
    "BLOCKED",
]

EXPECTED_ALEMBIC_HEAD = "0005_user_reports_and_privacy"


@dataclass(frozen=True)
class DiagnosticCheckResult:
    service: str
    status: CheckStatus
    configured: bool
    detail: str
    latency_ms: int | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def check_postgresql() -> DiagnosticCheckResult:
    settings = get_settings()
    safe_url = mask_database_url(settings.DATABASE_URL)
    start = time.monotonic()
    ok, detail = check_database_connection()
    latency = max(1, int((time.monotonic() - start) * 1000))
    if not ok:
        return DiagnosticCheckResult(
            service="PostgreSQL",
            status="FAILED",
            configured=True,
            detail=f"{detail} (target: {safe_url})",
            latency_ms=latency,
        )

    db = SessionLocal()
    try:
        version_row = db.execute(text("SELECT version_num FROM alembic_version")).first()
        rev = version_row[0] if version_row else "none"
        if rev != EXPECTED_ALEMBIC_HEAD:
            return DiagnosticCheckResult(
                service="PostgreSQL",
                status="CONNECTED",
                configured=True,
                detail=(
                    f"Connected to {safe_url}, but Alembic revision is '{rev}' "
                    f"(expected '{EXPECTED_ALEMBIC_HEAD}'; run alembic upgrade head)."
                ),
                latency_ms=latency,
            )
        return DiagnosticCheckResult(
            service="PostgreSQL",
            status="CONNECTED",
            configured=True,
            detail=f"Connected to {safe_url}; Alembic at head '{rev}'.",
            latency_ms=latency,
        )
    except Exception:
        return DiagnosticCheckResult(
            service="PostgreSQL",
            status="CONNECTED",
            configured=True,
            detail=f"Connected to {safe_url}, but alembic_version table missing (run alembic upgrade head).",
            latency_ms=latency,
        )
    finally:
        db.close()


async def check_livekit() -> DiagnosticCheckResult:
    if not is_livekit_configured():
        return DiagnosticCheckResult(
            service="LiveKit Cloud / Server",
            status="WAITING_FOR_CREDENTIALS",
            configured=False,
            detail="Set real LIVEKIT_URL, LIVEKIT_API_KEY, and LIVEKIT_API_SECRET in backend/.env.",
        )

    start = time.monotonic()
    ok, detail = await verify_livekit_connection()
    latency = max(1, int((time.monotonic() - start) * 1000))
    return DiagnosticCheckResult(
        service="LiveKit Cloud / Server",
        status="CONNECTED" if ok else "FAILED",
        configured=True,
        detail=detail,
        latency_ms=latency,
    )


async def check_sarvam_asr() -> DiagnosticCheckResult:
    if not is_asr_configured():
        return DiagnosticCheckResult(
            service="Sarvam Streaming ASR",
            status="WAITING_FOR_CREDENTIALS",
            configured=False,
            detail="Set real SARVAM_API_KEY (or DEEPGRAM_API_KEY) in backend/.env.",
        )

    errors: list[str] = []

    async def _on_tx(_evt) -> None:
        return None

    async def _on_err(msg: str) -> None:
        errors.append(msg)

    start = time.monotonic()
    session = create_asr_session()
    try:
        await session.connect("ta", _on_tx, _on_err)
        await asyncio.sleep(0.25)
        latency = max(1, int((time.monotonic() - start) * 1000))
        if errors:
            return DiagnosticCheckResult(
                service="Sarvam Streaming ASR",
                status="FAILED",
                configured=True,
                detail=f"ASR handshake returned error: {errors[0]}",
                latency_ms=latency,
            )
        return DiagnosticCheckResult(
            service="Sarvam Streaming ASR",
            status="CONNECTED",
            configured=True,
            detail=f"WebSocket handshake succeeded ({session.provider_id}); locales={list(BCP47_LOCALE_MAP.values())}.",
            latency_ms=latency,
        )
    except Exception as exc:
        latency = max(1, int((time.monotonic() - start) * 1000))
        return DiagnosticCheckResult(
            service="Sarvam Streaming ASR",
            status="FAILED",
            configured=True,
            detail=f"ASR connection failed: {exc}",
            latency_ms=latency,
        )
    finally:
        await session.close()


async def check_sarvam_translation() -> DiagnosticCheckResult:
    if not is_translation_configured():
        return DiagnosticCheckResult(
            service="Sarvam Text Translation",
            status="WAITING_FOR_CREDENTIALS",
            configured=False,
            detail="Set real SARVAM_API_KEY (or GOOGLE_TRANSLATE_API_KEY) in backend/.env.",
        )

    start = time.monotonic()
    provider = create_translation_provider()
    try:
        translated = await provider.translate("வணக்கம்", "ta", "hi")
        latency = max(1, int((time.monotonic() - start) * 1000))
        return DiagnosticCheckResult(
            service="Sarvam Text Translation",
            status="CONNECTED",
            configured=True,
            detail=f"Translation succeeded via {provider.provider_id} (ta->hi returned {len(translated)} chars).",
            latency_ms=latency,
        )
    except Exception as exc:
        latency = max(1, int((time.monotonic() - start) * 1000))
        return DiagnosticCheckResult(
            service="Sarvam Text Translation",
            status="FAILED",
            configured=True,
            detail=f"Translation failed: {exc}",
            latency_ms=latency,
        )


async def check_sarvam_tts() -> DiagnosticCheckResult:
    if not is_tts_configured():
        return DiagnosticCheckResult(
            service="Sarvam Streaming TTS",
            status="WAITING_FOR_CREDENTIALS",
            configured=False,
            detail="Set real SARVAM_API_KEY in backend/.env.",
        )

    start = time.monotonic()
    provider = create_tts_provider()
    total_bytes = 0
    first_byte_ms: int | None = None
    try:
        async for chunk in provider.synthesize_stream("नमस्ते", "hi", "neutral"):
            if chunk:
                if first_byte_ms is None:
                    first_byte_ms = max(1, int((time.monotonic() - start) * 1000))
                total_bytes += len(chunk)
        if total_bytes == 0:
            return DiagnosticCheckResult(
                service="Sarvam Streaming TTS",
                status="FAILED",
                configured=True,
                detail="TTS stream completed without returning PCM audio bytes.",
                latency_ms=max(1, int((time.monotonic() - start) * 1000)),
            )
        return DiagnosticCheckResult(
            service="Sarvam Streaming TTS",
            status="CONNECTED",
            configured=True,
            detail=f"Received {total_bytes} PCM16 bytes via {provider.provider_id} (first byte {first_byte_ms}ms).",
            latency_ms=first_byte_ms,
        )
    except Exception as exc:
        return DiagnosticCheckResult(
            service="Sarvam Streaming TTS",
            status="FAILED",
            configured=True,
            detail=f"Streaming TTS failed: {exc}",
            latency_ms=max(1, int((time.monotonic() - start) * 1000)),
        )


def check_jwt_secret() -> DiagnosticCheckResult:
    settings = get_settings()
    configured = is_configured_value(settings.SECRET_KEY)
    return DiagnosticCheckResult(
        service="App SECRET_KEY",
        status="CONNECTED" if configured else "WAITING_FOR_CREDENTIALS",
        configured=configured,
        detail=(
            "Custom SECRET_KEY configured."
            if configured
            else "Using development fallback secret; set a random SECRET_KEY in backend/.env."
        ),
    )


async def run_live_diagnostics() -> list[DiagnosticCheckResult]:
    """Run all infrastructure and provider diagnostics without faking results."""
    results = [
        check_jwt_secret(),
        check_postgresql(),
        await check_livekit(),
        await check_sarvam_asr(),
        await check_sarvam_translation(),
        await check_sarvam_tts(),
    ]
    return results
