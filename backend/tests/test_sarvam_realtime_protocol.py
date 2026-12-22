import asyncio
import base64
import json
import socket
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse
import uuid

from fastapi.testclient import TestClient
import jwt as pyjwt
import pytest
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.services import caption_providers
from app.services.caption_pipeline import CaptionPipelineService
from app.services.caption_providers import (
    ASRTranscriptEvent,
    SARVAM_STUDIO_VOICES,
    SarvamStreamingASRSession,
    StreamingTTSProvider,
    TextTranslationProvider,
)
from app.services.livekit_audio_worker import CallCaptionWorker, caption_worker_manager
from app.services.tts_dispatcher import tts_dispatcher
from tests.conftest import create_user_with_token


class _FakeWebSocket:
    """In-memory async websocket fake for deterministic ASR protocol tests."""

    def __init__(self, incoming_messages: list[str] | None = None) -> None:
        self.sent: list[str] = []
        self.closed = False
        self._queue: asyncio.Queue[str | None] = asyncio.Queue()
        for msg in incoming_messages or []:
            self._queue.put_nowait(msg)

    async def send(self, payload: str) -> None:
        self.sent.append(payload)

    async def close(self) -> None:
        self.closed = True
        self._queue.put_nowait(None)

    def push(self, payload: dict) -> None:
        self._queue.put_nowait(json.dumps(payload))

    def __aiter__(self):
        return self

    async def __anext__(self) -> str:
        item = await self._queue.get()
        if item is None:
            raise StopAsyncIteration
        return item


def test_sarvam_asr_realtime_protocol_audio_and_events(monkeypatch) -> None:
    captured_connect: list[dict] = []
    fake_ws = _FakeWebSocket()

    async def _fake_connect(url: str, **kwargs):
        captured_connect.append({"url": url, "kwargs": kwargs})
        return fake_ws

    monkeypatch.setattr(caption_providers.websockets, "connect", _fake_connect)

    async def _run() -> None:
        transcripts: list[ASRTranscriptEvent] = []
        errors: list[str] = []

        async def _on_t(evt: ASRTranscriptEvent) -> None:
            transcripts.append(evt)

        async def _on_e(msg: str) -> None:
            errors.append(msg)

        session = SarvamStreamingASRSession(
            api_key="test-key",
            ws_url="wss://api.sarvam.ai/speech-to-text-realtime/ws",
            model="saaras:v4",
            retry_backoff_base=0.0,
        )
        await session.connect("ta", _on_t, _on_e)

        # Verify query params, auth header, and >= 15s open_timeout
        assert len(captured_connect) == 1
        parsed = urlparse(captured_connect[0]["url"])
        qs = parse_qs(parsed.query)
        assert qs["model"] == ["saaras:v4"]
        assert qs["language_code"] == ["ta-IN"]
        assert qs["encoding"] == ["linear16"]
        assert qs["sample_rate"] == ["16000"]
        assert captured_connect[0]["kwargs"]["additional_headers"] == {
            "Api-Subscription-Key": "test-key"
        }
        assert captured_connect[0]["kwargs"]["open_timeout"] >= 25.0
        assert captured_connect[0]["kwargs"]["family"] == socket.AF_INET

        # Send PCM16 audio frame and verify audio_input payload format
        sample_pcm = b"\x01\x02" * 160
        await session.send_audio_pcm16(sample_pcm)
        await session.flush()

        sent_audio = json.loads(fake_ws.sent[0])
        assert sent_audio == {
            "event": "audio_input",
            "audio": base64.b64encode(sample_pcm).decode("ascii"),
        }
        sent_flush = json.loads(fake_ws.sent[1])
        assert sent_flush == {"event": "flush"}

        # Push lifecycle, partial, final, and non-fatal error events
        fake_ws.push({"event": "session.begin", "request_id": "req-1"})
        fake_ws.push({"event": "vad.speech_start", "utterance_idx": 0})
        fake_ws.push(
            {
                "event": "transcript.partial",
                "utterance_idx": 0,
                "text": "வணக்கம் நண்பா",
            }
        )
        fake_ws.push({"event": "vad.speech_end", "utterance_idx": 0})
        fake_ws.push(
            {
                "event": "transcript.final",
                "utterance_idx": 0,
                "text": "வணக்கம் நண்பா எப்படி இருக்கீங்க",
            }
        )
        fake_ws.push({"event": "error", "message": "Temporary audio warning"})

        await asyncio.sleep(0.05)
        await session.close()

        assert len(transcripts) == 2
        partial, final = transcripts
        assert partial.is_final is False
        assert final.is_final is True
        assert partial.utterance_id == final.utterance_id
        assert partial.language_code == "ta"
        assert final.text == "வணக்கம் நண்பா எப்படி இருக்கீங்க"
        assert errors == ["Sarvam ASR error: Temporary audio warning"]

    asyncio.run(_run())


def test_sarvam_asr_bounded_connect_retry_without_duplicate_streams(monkeypatch) -> None:
    attempts = 0
    open_sockets: list[_FakeWebSocket] = []

    async def _flaky_connect(url: str, **kwargs):
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise TimeoutError("timed out during opening handshake")
        ws = _FakeWebSocket()
        open_sockets.append(ws)
        return ws

    monkeypatch.setattr(caption_providers.websockets, "connect", _flaky_connect)

    async def _run() -> None:
        errors: list[str] = []
        session = SarvamStreamingASRSession(
            api_key="test-key",
            ws_url="wss://api.sarvam.ai/speech-to-text-realtime/ws",
            connect_max_attempts=3,
            retry_backoff_base=0.0,
        )
        await session.connect("en", lambda _e: asyncio.sleep(0), lambda m: errors.append(m))  # type: ignore[arg-type]
        assert attempts == 3
        assert len(open_sockets) == 1
        assert errors == []
        await session.close()

    asyncio.run(_run())

    # Bounded failure raises cleanly after max attempts
    attempts = 0

    async def _always_timeout(url: str, **kwargs):
        nonlocal attempts
        attempts += 1
        raise TimeoutError("timed out during opening handshake")

    monkeypatch.setattr(caption_providers.websockets, "connect", _always_timeout)

    async def _run_fail() -> None:
        session = SarvamStreamingASRSession(
            api_key="test-key",
            ws_url="wss://api.sarvam.ai/speech-to-text-realtime/ws",
            connect_max_attempts=3,
            retry_backoff_base=0.0,
        )
        with pytest.raises(TimeoutError):
            await session.connect("hi", lambda _e: asyncio.sleep(0), lambda _m: asyncio.sleep(0))  # type: ignore[arg-type]
        assert attempts == 3

    asyncio.run(_run_fail())


def test_sarvam_tts_speaker_mappings_for_all_six_languages() -> None:
    expected = {
        "en": {"neutral": "simran_en_customer", "female": "simran_en_customer", "male": "shubh_en_narration"},
        "hi": {"neutral": "kavya_hi_conversational", "female": "kavya_hi_conversational", "male": "shubh_hi_customer"},
        "ta": {"neutral": "nila_ta_customer", "female": "nila_ta_customer", "male": "arun_ta_customer"},
        "te": {"neutral": "kavitha_te_conversation", "female": "kavitha_te_conversation", "male": "tarun_te_narration"},
        "ml": {"neutral": "anagha_ml_companion", "female": "anagha_ml_companion", "male": "sreejith_ml_customer"},
        "kn": {"neutral": "chaitra_kn_conversation", "female": "chaitra_kn_conversation", "male": "chetan_kn_conversation"},
    }
    assert set(SARVAM_STUDIO_VOICES.keys()) == {"en", "hi", "ta", "te", "ml", "kn"}
    for lang, roles in expected.items():
        assert SARVAM_STUDIO_VOICES[lang] == roles
        for speaker in roles.values():
            assert speaker not in {"meera", "shubh", "anbu_ta_conversational"}


class _RecordingMT(TextTranslationProvider):
    provider_id = "test:mt"

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str]] = []

    async def translate(self, text: str, source_language: str, target_language: str) -> str:
        self.calls.append((text, source_language, target_language))
        return f"[{target_language}] {text}"


class _RecordingTTS(StreamingTTSProvider):
    provider_id = "test:tts"

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str]] = []

    async def synthesize_stream(
        self,
        text: str,
        language_code: str,
        voice_gender: str = "neutral",
        cancel_event: asyncio.Event | None = None,
    ):
        self.calls.append((text, language_code, voice_gender))
        yield b"\x00\x01" * 320


def test_consent_same_language_skip_and_two_way_audio_isolation(
    client: TestClient, db_session: Session, monkeypatch
) -> None:
    monkeypatch.setenv("LIVEKIT_URL", "wss://test.livekit.cloud")
    monkeypatch.setenv("LIVEKIT_API_KEY", "APITestKey123")
    monkeypatch.setenv("LIVEKIT_API_SECRET", "SuperSecretLiveKitSigningKeyAtLeast32Chars!")
    get_settings.cache_clear()

    async def _noop_sync(*_args, **_kwargs):
        return None

    monkeypatch.setattr(caption_worker_manager, "sync_call", _noop_sync)

    user_a = create_user_with_token(client, "twoway_a@example.com", "twoway_a", "Speaker A", "ta")
    user_b = create_user_with_token(client, "twoway_b@example.com", "twoway_b", "Speaker B", "hi")
    headers_a = {"Authorization": f"Bearer {user_a['tokens']['access_token']}"}
    headers_b = {"Authorization": f"Bearer {user_b['tokens']['access_token']}"}

    create_resp = client.post(
        "/api/v1/calls",
        headers=headers_a,
        json={"callee_id": user_b["user"]["id"], "call_type": "voice"},
    )
    assert create_resp.status_code == 201
    call_id = create_resp.json()["call"]["id"]
    call_uuid = uuid.UUID(call_id)
    assert client.post(f"/api/v1/calls/{call_id}/accept", headers=headers_b).status_code == 200

    # Enable captions & voice consent ONLY for A at first -> B does NOT receive synthesized audio
    assert (
        client.patch(
            f"/api/v1/calls/{call_id}/captions/config",
            headers=headers_a,
            json={
                "speech_processing_consent": True,
                "voice_translation_consent": True,
                "translated_audio_enabled": True,
                "captions_enabled": True,
                "spoken_language_code": "ta",
                "caption_target_language_code": "ta",
            },
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/calls/{call_id}/captions/config",
            headers=headers_b,
            json={
                "speech_processing_consent": True,
                "voice_translation_consent": False,
                "translated_audio_enabled": False,
                "captions_enabled": True,
                "spoken_language_code": "ta",
                "caption_target_language_code": "ta",
            },
        ).status_code
        == 200
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=db_session.get_bind()
    )
    pipeline = CaptionPipelineService()
    translator = _RecordingMT()
    tts = _RecordingTTS()
    pcm_targets: list[uuid.UUID] = []

    async def _sink(recipient_id: uuid.UUID, _pcm: bytes, _ev: asyncio.Event) -> None:
        pcm_targets.append(recipient_id)

    tts_dispatcher.register_call_sink(call_uuid, _sink)

    async def _run() -> None:
        # 1) Same language (ta == ta): translation & TTS must be skipped
        await pipeline.process_asr_transcript(
            call_id=call_uuid,
            speaker_id=uuid.UUID(user_a["user"]["id"]),
            event=ASRTranscriptEvent(
                utterance_id="utt-same-1",
                sequence_number=1,
                text="வணக்கம்",
                language_code="ta",
                is_final=True,
                speech_final=True,
                provider_name="sarvam:saaras:v4",
            ),
            translation_provider=translator,
            tts_provider_factory=lambda: tts,
            session_factory=TestingSessionLocal,
        )
        assert translator.calls == []
        assert tts.calls == []

        # 2) Duplicate sequence_number for same utterance is ignored
        await pipeline.process_asr_transcript(
            call_id=call_uuid,
            speaker_id=uuid.UUID(user_a["user"]["id"]),
            event=ASRTranscriptEvent(
                utterance_id="utt-same-1",
                sequence_number=1,
                text="வணக்கம்",
                language_code="ta",
                is_final=True,
                speech_final=True,
                provider_name="sarvam:saaras:v4",
            ),
            translation_provider=translator,
            tts_provider_factory=lambda: tts,
            session_factory=TestingSessionLocal,
        )
        assert translator.calls == []

        # Worker offloads DB state loading via asyncio.to_thread without error
        worker = CallCaptionWorker(
            call_uuid, f"bridgetalk-{call_id}", session_factory=TestingSessionLocal
        )
        active, states = await asyncio.to_thread(worker._load_participant_preferences_sync)
        assert active is True
        assert len(states) == 2

    try:
        asyncio.run(_run())

        # Enable B translated voice + switch B target to Hindi
        assert (
            client.patch(
                f"/api/v1/calls/{call_id}/captions/config",
                headers=headers_b,
                json={
                    "voice_translation_consent": True,
                    "translated_audio_enabled": True,
                    "spoken_language_code": "hi",
                    "caption_target_language_code": "hi",
                },
            ).status_code
            == 200
        )

        async def _run_two_way() -> None:
            # A speaks Tamil -> B gets Hindi TTS
            await pipeline.process_asr_transcript(
                call_id=call_uuid,
                speaker_id=uuid.UUID(user_a["user"]["id"]),
                event=ASRTranscriptEvent(
                    utterance_id="utt-a-ta-1",
                    sequence_number=2,
                    text="நான் நலமாக இருக்கிறேன்",
                    language_code="ta",
                    is_final=True,
                    speech_final=True,
                    provider_name="sarvam:saaras:v4",
                ),
                translation_provider=translator,
                tts_provider_factory=lambda: tts,
                session_factory=TestingSessionLocal,
            )
            # B speaks Hindi -> A gets Tamil TTS
            await pipeline.process_asr_transcript(
                call_id=call_uuid,
                speaker_id=uuid.UUID(user_b["user"]["id"]),
                event=ASRTranscriptEvent(
                    utterance_id="utt-b-hi-1",
                    sequence_number=1,
                    text="मैं भी ठीक हूँ",
                    language_code="hi",
                    is_final=True,
                    speech_final=True,
                    provider_name="sarvam:saaras:v4",
                ),
                translation_provider=translator,
                tts_provider_factory=lambda: tts,
                session_factory=TestingSessionLocal,
            )
            for key in [
                (call_uuid, uuid.UUID(user_a["user"]["id"])),
                (call_uuid, uuid.UUID(user_b["user"]["id"])),
            ]:
                ch = tts_dispatcher._channels.get(key)
                if ch and ch._worker_task:
                    await ch._worker_task

        asyncio.run(_run_two_way())

        assert ("நான் நலமாக இருக்கிறேன்", "ta", "hi") in translator.calls
        assert ("मैं भी ठीक हूँ", "hi", "ta") in translator.calls
        assert ("[hi] நான் நலமாக இருக்கிறேன்", "hi", "neutral") in tts.calls
        assert ("[ta] मैं भी ठीक हूँ", "ta", "neutral") in tts.calls
        assert uuid.UUID(user_a["user"]["id"]) in pcm_targets
        assert uuid.UUID(user_b["user"]["id"]) in pcm_targets
    finally:
        asyncio.run(tts_dispatcher.stop_call(call_uuid))
        get_settings.cache_clear()


def test_worker_token_is_visible_and_diagnostic_error_classifies_stages(monkeypatch) -> None:
    monkeypatch.setenv("LIVEKIT_URL", "wss://test.livekit.cloud")
    monkeypatch.setenv("LIVEKIT_API_KEY", "APITestKey123")
    monkeypatch.setenv("LIVEKIT_API_SECRET", "SuperSecretLiveKitSigningKeyAtLeast32Chars!")
    get_settings.cache_clear()

    call_id = uuid.uuid4()
    worker = CallCaptionWorker(call_id, f"bt-{call_id}")
    token = worker._mint_worker_token()
    claims = pyjwt.decode(token, options={"verify_signature": False})
    assert claims["sub"] == f"bt-caption-worker-{call_id}"
    assert claims["video"]["hidden"] is False
    assert claims["video"]["canPublish"] is True
    assert claims["video"]["canSubscribe"] is True

    async def _always_timeout(url: str, **kwargs):
        raise TimeoutError("timed out during opening handshake")

    async def _fake_diagnose(ws_url: str, exc: Exception, elapsed_s: float) -> str:
        return f"[WebSocket] upgrade failed ({type(exc).__name__})"

    monkeypatch.setattr(caption_providers.websockets, "connect", _always_timeout)
    monkeypatch.setattr(caption_providers, "_diagnose_ws_connect_failure", _fake_diagnose)

    async def _run_diag():
        session = SarvamStreamingASRSession(
            api_key="test-key",
            ws_url="wss://api.sarvam.ai/speech-to-text-realtime/ws",
            connect_max_attempts=1,
            retry_backoff_base=0.0,
        )
        with pytest.raises(TimeoutError) as exc_info:
            await session.connect("ta", lambda _e: asyncio.sleep(0), lambda _m: asyncio.sleep(0))  # type: ignore[arg-type]
        assert "[WebSocket]" in str(exc_info.value)

    asyncio.run(_run_diag())
    get_settings.cache_clear()
