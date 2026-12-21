import asyncio
from typing import AsyncIterator
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.models.call import CallTranscriptEntry
from app.services.caption_pipeline import CaptionPipelineService
from app.services.caption_providers import (
    ASRTranscriptEvent,
    StreamingTTSProvider,
    TTSExecutionError,
    TextTranslationProvider,
)
from app.services.livekit_audio_worker import (
    caption_worker_manager,
    is_synthesized_track_or_worker,
)
from app.services.tts_dispatcher import tts_dispatcher
from tests.conftest import create_user_with_token


class TamilHindiTestTranslator(TextTranslationProvider):
    provider_id = "test:ta-hi-translator"

    async def translate(
        self, text: str, source_language: str, target_language: str
    ) -> str:
        await asyncio.sleep(0.01)
        return f"[{source_language}->{target_language}] {text}"


class MockStreamingTTSProvider(StreamingTTSProvider):
    provider_id = "test:streaming-tts"

    def __init__(self, chunk_delay: float = 0.01, chunks: int = 4, fail: bool = False):
        self.chunk_delay = chunk_delay
        self.chunks = chunks
        self.fail = fail
        self.calls: list[tuple[str, str, str]] = []

    async def synthesize_stream(
        self,
        text: str,
        language_code: str,
        voice_gender: str = "neutral",
        cancel_event: asyncio.Event | None = None,
    ) -> AsyncIterator[bytes]:
        self.calls.append((text, language_code, voice_gender))
        if self.fail:
            raise TTSExecutionError("TTS streaming socket disconnected")
        for idx in range(self.chunks):
            if cancel_event is not None and cancel_event.is_set():
                break
            await asyncio.sleep(self.chunk_delay)
            # Yield 640 bytes (20ms 16kHz mono PCM16) tagged with index byte
            yield bytes([(idx + 1) % 250]) * 640


@pytest.fixture()
def livekit_env(monkeypatch):
    monkeypatch.setenv("LIVEKIT_URL", "wss://test.livekit.cloud")
    monkeypatch.setenv("LIVEKIT_API_KEY", "APITestKey123")
    monkeypatch.setenv("LIVEKIT_API_SECRET", "SuperSecretLiveKitSigningKeyAtLeast32Chars!")
    get_settings.cache_clear()

    async def _noop_sync(*_args, **_kwargs):
        return None

    monkeypatch.setattr(caption_worker_manager, "sync_call", _noop_sync)
    yield
    get_settings.cache_clear()


def test_feedback_loop_guard() -> None:
    assert is_synthesized_track_or_worker("bt-caption-worker-1234", "") is True
    assert (
        is_synthesized_track_or_worker(
            "00000000-0000-0000-0000-000000000001",
            "translated-audio-for-00000000-0000-0000-0000-000000000001",
        )
        is True
    )
    assert (
        is_synthesized_track_or_worker(
            "00000000-0000-0000-0000-000000000001", "microphone"
        )
        is False
    )


def test_tamil_to_hindi_and_hindi_to_tamil_translated_audio_and_latency(
    client: TestClient, db_session: Session, livekit_env
) -> None:
    tamil_user = create_user_with_token(
        client, "ananya_tts@example.com", "ananya_tts", "Ananya Raman", "ta"
    )
    hindi_user = create_user_with_token(
        client, "rohan_tts@example.com", "rohan_tts", "Rohan Mehta", "hi"
    )
    token_ta = tamil_user["tokens"]["access_token"]
    token_hi = hindi_user["tokens"]["access_token"]
    headers_ta = {"Authorization": f"Bearer {token_ta}"}
    headers_hi = {"Authorization": f"Bearer {token_hi}"}

    create_resp = client.post(
        "/api/v1/calls",
        headers=headers_ta,
        json={"callee_id": hindi_user["user"]["id"], "call_type": "voice"},
    )
    assert create_resp.status_code == 201
    call_id = create_resp.json()["call"]["id"]
    call_uuid = uuid.UUID(call_id)
    assert client.post(f"/api/v1/calls/{call_id}/accept", headers=headers_hi).status_code == 200

    # Enabling translated_audio_enabled without voice_translation_consent must fail
    bad_consent = client.patch(
        f"/api/v1/calls/{call_id}/captions/config",
        headers=headers_hi,
        json={"translated_audio_enabled": True},
    )
    assert bad_consent.status_code == 400

    # Grant consents & configure independent preferences (listening_mode, volume, captions)
    assert (
        client.patch(
            f"/api/v1/calls/{call_id}/captions/config",
            headers=headers_ta,
            json={
                "speech_processing_consent": True,
                "voice_translation_consent": True,
                "translated_audio_enabled": True,
                "captions_enabled": True,
                "listening_mode": "both",
                "translated_audio_volume": 1.15,
            },
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/calls/{call_id}/captions/config",
            headers=headers_hi,
            json={
                "speech_processing_consent": True,
                "voice_translation_consent": True,
                "translated_audio_enabled": True,
                "captions_enabled": False,  # Translated audio enabled independently of captions!
                "listening_mode": "translated",
                "translated_audio_volume": 0.9,
            },
        ).status_code
        == 200
    )

    received_audio_by_recipient: dict[uuid.UUID, list[bytes]] = {}

    async def _recording_sink(
        recipient_id: uuid.UUID, pcm_bytes: bytes, _cancel: asyncio.Event
    ) -> None:
        received_audio_by_recipient.setdefault(recipient_id, []).append(pcm_bytes)

    tts_dispatcher.register_call_sink(call_uuid, _recording_sink)
    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=db_session.get_bind()
    )
    pipeline = CaptionPipelineService()
    translator = TamilHindiTestTranslator()
    tts_provider = MockStreamingTTSProvider(chunk_delay=0.005, chunks=3)

    ta_uid = uuid.UUID(tamil_user["user"]["id"])
    hi_uid = uuid.UUID(hindi_user["user"]["id"])

    try:
        with client.websocket_connect(f"/api/v1/calls/ws?token={token_ta}") as ws_ta:
            assert ws_ta.receive_json()["event"] == "signaling.connected"
            with client.websocket_connect(f"/api/v1/calls/ws?token={token_hi}") as ws_hi:
                assert ws_hi.receive_json()["event"] == "signaling.connected"

                async def _run_bidirectional() -> None:
                    # Tamil -> Hindi
                    await pipeline.process_asr_transcript(
                        call_id=call_uuid,
                        speaker_id=ta_uid,
                        event=ASRTranscriptEvent(
                            utterance_id="utt-ta-hi-1",
                            sequence_number=1,
                            text="வணக்கம் ரோஹன், நீங்கள் தயாரா?",
                            language_code="ta",
                            is_final=True,
                            speech_final=True,
                            provider_name="sarvam:saaras:v4",
                        ),
                        translation_provider=translator,
                        tts_provider_factory=lambda: tts_provider,
                        session_factory=TestingSessionLocal,
                    )
                    # Wait for TTS queue to finish
                    await asyncio.sleep(0.1)

                    # Hindi -> Tamil
                    await pipeline.process_asr_transcript(
                        call_id=call_uuid,
                        speaker_id=hi_uid,
                        event=ASRTranscriptEvent(
                            utterance_id="utt-hi-ta-1",
                            sequence_number=1,
                            text="हाँ अनन्या, मैं बिल्कुल तैयार हूँ।",
                            language_code="hi",
                            is_final=True,
                            speech_final=True,
                            provider_name="sarvam:saaras:v4",
                        ),
                        translation_provider=translator,
                        tts_provider_factory=lambda: tts_provider,
                        session_factory=TestingSessionLocal,
                    )
                    await asyncio.sleep(0.1)

                asyncio.run(_run_bidirectional())

                # Hindi listener has captions_enabled=False, so only receives TTS sync events!
                hi_events = []
                for _ in range(3):
                    hi_events.append(ws_hi.receive_json())
                assert [e["event"] for e in hi_events] == [
                    "tts.synthesizing",
                    "tts.playing",
                    "tts.completed",
                ]
                assert hi_events[0]["data"]["utterance_id"] == "utt-ta-hi-1"
                assert hi_events[1]["data"]["utterance_id"] == "utt-ta-hi-1"
                assert hi_events[1]["data"]["first_audio_latency_ms"] >= 1
                assert hi_events[2]["data"]["total_duration_ms"] == 60

                # Tamil listener has captions_enabled=True AND translated_audio_enabled=True
                ta_events = []
                for _ in range(6):
                    ta_events.append(ws_ta.receive_json())
                ta_names = [e["event"] for e in ta_events]
                assert "caption.final" in ta_names
                assert "tts.synthesizing" in ta_names
                assert "tts.playing" in ta_names
                assert "tts.completed" in ta_names

                # Verify both recipients received their own translated PCM audio frames
                assert len(received_audio_by_recipient[hi_uid]) == 3
                assert len(received_audio_by_recipient[ta_uid]) == 3

                # Verify TTS calls used target languages hi then ta
                assert tts_provider.calls[0][1] == "hi"
                assert tts_provider.calls[1][1] == "ta"

        rows = db_session.scalars(
            select(CallTranscriptEntry).where(
                CallTranscriptEntry.call_session_id == call_uuid
            )
        ).all()
        assert len(rows) == 2
        for row in rows:
            assert row.translation_latency_ms is not None and row.translation_latency_ms >= 1
            assert (
                row.tts_first_byte_latency_ms is not None
                and row.tts_first_byte_latency_ms >= 1
            )
            assert row.tts_status == "completed"
    finally:
        asyncio.run(tts_dispatcher.stop_call(call_uuid))


def test_tts_correction_cancellation_and_error_handling(
    client: TestClient, db_session: Session, livekit_env
) -> None:
    user_a = create_user_with_token(
        client, "corr_a@example.com", "corr_a", "Speaker A", "ta"
    )
    user_b = create_user_with_token(
        client, "corr_b@example.com", "corr_b", "Listener B", "hi"
    )
    headers_a = {"Authorization": f"Bearer {user_a['tokens']['access_token']}"}
    headers_b = {"Authorization": f"Bearer {user_b['tokens']['access_token']}"}
    token_b = user_b["tokens"]["access_token"]

    call_id = client.post(
        "/api/v1/calls",
        headers=headers_a,
        json={"callee_id": user_b["user"]["id"], "call_type": "voice"},
    ).json()["call"]["id"]
    call_uuid = uuid.UUID(call_id)
    client.post(f"/api/v1/calls/{call_id}/accept", headers=headers_b)

    client.patch(
        f"/api/v1/calls/{call_id}/captions/config",
        headers=headers_a,
        json={"speech_processing_consent": True},
    )
    client.patch(
        f"/api/v1/calls/{call_id}/captions/config",
        headers=headers_b,
        json={
            "speech_processing_consent": True,
            "voice_translation_consent": True,
            "translated_audio_enabled": True,
        },
    )

    delivered_frames: list[bytes] = []

    async def _sink(_rid: uuid.UUID, pcm: bytes, _cancel: asyncio.Event) -> None:
        delivered_frames.append(pcm)

    tts_dispatcher.register_call_sink(call_uuid, _sink)
    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=db_session.get_bind()
    )
    pipeline = CaptionPipelineService()
    translator = TamilHindiTestTranslator()
    slow_tts = MockStreamingTTSProvider(chunk_delay=0.04, chunks=5)
    failing_tts = MockStreamingTTSProvider(fail=True)

    a_uid = uuid.UUID(user_a["user"]["id"])

    try:
        with client.websocket_connect(f"/api/v1/calls/ws?token={token_b}") as ws_b:
            assert ws_b.receive_json()["event"] == "signaling.connected"

            async def _run_cancel_and_error() -> None:
                # Start slow utterance utt-1, then immediately supersede with utt-1-rev2
                await pipeline.process_asr_transcript(
                    call_id=call_uuid,
                    speaker_id=a_uid,
                    event=ASRTranscriptEvent(
                        utterance_id="utt-1",
                        sequence_number=1,
                        text="பழைய உரை",
                        language_code="ta",
                        is_final=True,
                        speech_final=True,
                        provider_name="sarvam:saaras:v4",
                    ),
                    translation_provider=translator,
                    tts_provider_factory=lambda: slow_tts,
                    session_factory=TestingSessionLocal,
                )
                await asyncio.sleep(0.02)
                await pipeline.process_asr_transcript(
                    call_id=call_uuid,
                    speaker_id=a_uid,
                    event=ASRTranscriptEvent(
                        utterance_id="utt-1-rev2",
                        supersedes_utterance_id="utt-1",
                        sequence_number=2,
                        text="திருத்தப்பட்ட உரை",
                        language_code="ta",
                        is_final=True,
                        speech_final=True,
                        provider_name="sarvam:saaras:v4",
                    ),
                    translation_provider=translator,
                    tts_provider_factory=lambda: slow_tts,
                    session_factory=TestingSessionLocal,
                )
                # Wait deterministically for the recipient TTS queue worker to finish
                channel = tts_dispatcher._channels.get((call_uuid, uuid.UUID(user_b["user"]["id"])))
                if channel and channel._worker_task:
                    await channel._worker_task

                # Trigger TTS failure
                await pipeline.process_asr_transcript(
                    call_id=call_uuid,
                    speaker_id=a_uid,
                    event=ASRTranscriptEvent(
                        utterance_id="utt-err",
                        sequence_number=3,
                        text="சோதனை",
                        language_code="ta",
                        is_final=True,
                        speech_final=True,
                        provider_name="sarvam:saaras:v4",
                    ),
                    translation_provider=translator,
                    tts_provider_factory=lambda: failing_tts,
                    session_factory=TestingSessionLocal,
                )
                channel = tts_dispatcher._channels.get((call_uuid, uuid.UUID(user_b["user"]["id"])))
                if channel and channel._worker_task:
                    await channel._worker_task

            asyncio.run(_run_cancel_and_error())

            ws_b.send_text("ping")
            events = []
            while True:
                msg = ws_b.receive_json()
                if msg["event"] == "pong":
                    break
                events.append(msg)

            cancelled_events = [
                e for e in events if e["event"] == "tts.cancelled"
            ]
            assert any(
                e["data"]["utterance_id"] == "utt-1"
                and e["data"]["reason"] == "source_corrected"
                for e in cancelled_events
            )
            error_events = [e for e in events if e["event"] == "tts.error"]
            assert len(error_events) == 1
            assert error_events[0]["data"]["utterance_id"] == "utt-err"
    finally:
        asyncio.run(tts_dispatcher.stop_call(call_uuid))
