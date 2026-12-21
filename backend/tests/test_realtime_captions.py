import asyncio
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
    TextTranslationProvider,
    TranslationExecutionError,
)
from app.services.livekit_audio_worker import caption_worker_manager
from tests.conftest import create_user_with_token


class RecordingTranslationProvider(TextTranslationProvider):
    """Test double verifying exact source/target language routing without hardcoding app logic."""

    provider_id = "test:translator"

    def __init__(self, fail_for_text: str | None = None) -> None:
        self.calls: list[tuple[str, str, str]] = []
        self.fail_for_text = fail_for_text

    async def translate(
        self, text: str, source_language: str, target_language: str
    ) -> str:
        self.calls.append((text, source_language, target_language))
        if self.fail_for_text and self.fail_for_text in text:
            raise TranslationExecutionError("Upstream translation timeout")
        return f"[{target_language}] {text}"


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


def test_two_way_captions_consent_dedupe_midcall_prefs_and_errors(
    client: TestClient, db_session: Session, livekit_env
) -> None:
    person_a = create_user_with_token(
        client, "tamilspeaker@example.com", "tamil_a", "Ananya Tamil", "ta"
    )
    person_b = create_user_with_token(
        client, "hindispeaker@example.com", "hindi_b", "Rohan Hindi", "hi"
    )
    outsider = create_user_with_token(
        client, "outsider_cap@example.com", "outsider_c", "Outsider", "en"
    )

    token_a = person_a["tokens"]["access_token"]
    token_b = person_b["tokens"]["access_token"]
    token_c = outsider["tokens"]["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}
    headers_c = {"Authorization": f"Bearer {token_c}"}

    # Create & accept call
    create_resp = client.post(
        "/api/v1/calls",
        headers=headers_a,
        json={"callee_id": person_b["user"]["id"], "call_type": "video"},
    )
    assert create_resp.status_code == 201
    call_id = create_resp.json()["call"]["id"]
    call_uuid = uuid.UUID(call_id)

    accept_resp = client.post(
        f"/api/v1/calls/{call_id}/accept", headers=headers_b
    )
    assert accept_resp.status_code == 200

    # Outsider cannot read or update caption config
    assert (
        client.get(f"/api/v1/calls/{call_id}/captions/config", headers=headers_c).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/calls/{call_id}/captions/config",
            headers=headers_c,
            json={"speech_processing_consent": True},
        ).status_code
        == 403
    )

    # Initial consent defaults to False
    cfg_a = client.get(f"/api/v1/calls/{call_id}/captions/config", headers=headers_a)
    assert cfg_a.status_code == 200
    assert cfg_a.json()["self_state"]["speech_processing_consent"] is False
    assert cfg_a.json()["self_state"]["spoken_language_code"] == "ta"

    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=db_session.get_bind()
    )
    pipeline = CaptionPipelineService()
    translator = RecordingTranslationProvider(fail_for_text="FAIL_ME")

    # Without consent, ASR transcript is strictly ignored
    asyncio.run(
        pipeline.process_asr_transcript(
            call_id=call_uuid,
            speaker_id=uuid.UUID(person_a["user"]["id"]),
            event=ASRTranscriptEvent(
                utterance_id="utt-noconsent",
                sequence_number=1,
                text="வணக்கம்",
                language_code="ta",
                is_final=True,
                speech_final=True,
                provider_name="sarvam:saaras:v4",
            ),
            translation_provider=translator,
            session_factory=TestingSessionLocal,
        )
    )
    assert translator.calls == []

    # Both participants grant speech processing consent
    assert (
        client.patch(
            f"/api/v1/calls/{call_id}/captions/config",
            headers=headers_a,
            json={
                "speech_processing_consent": True,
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
                "spoken_language_code": "hi",
                "caption_target_language_code": "hi",
            },
        ).status_code
        == 200
    )

    with client.websocket_connect(f"/api/v1/calls/ws?token={token_a}") as ws_a:
        assert ws_a.receive_json()["event"] == "signaling.connected"
        with client.websocket_connect(f"/api/v1/calls/ws?token={token_b}") as ws_b:
            assert ws_b.receive_json()["event"] == "signaling.connected"

            # 1) Person A partial Tamil transcript
            asyncio.run(
                pipeline.process_asr_transcript(
                    call_id=call_uuid,
                    speaker_id=uuid.UUID(person_a["user"]["id"]),
                    event=ASRTranscriptEvent(
                        utterance_id="utt-a-1",
                        sequence_number=1,
                        text="வணக்கம்",
                        language_code="ta",
                        is_final=False,
                        speech_final=False,
                        provider_name="sarvam:saaras:v4",
                    ),
                    translation_provider=translator,
                    session_factory=TestingSessionLocal,
                )
            )
            evt_a_partial = ws_a.receive_json()
            evt_b_partial = ws_b.receive_json()
            assert evt_a_partial["event"] == "caption.partial"
            assert evt_a_partial["data"]["is_final"] is False
            assert evt_a_partial["data"]["original_text"] == "வணக்கம்"
            assert evt_b_partial["event"] == "caption.partial"

            # 2) Person A finalized Tamil transcript -> Person B receives Hindi translation
            asyncio.run(
                pipeline.process_asr_transcript(
                    call_id=call_uuid,
                    speaker_id=uuid.UUID(person_a["user"]["id"]),
                    event=ASRTranscriptEvent(
                        utterance_id="utt-a-1",
                        sequence_number=2,
                        text="வணக்கம், நீங்கள் எப்படி இருக்கிறீர்கள்?",
                        language_code="ta",
                        is_final=True,
                        speech_final=True,
                        provider_name="sarvam:saaras:v4",
                    ),
                    translation_provider=translator,
                    session_factory=TestingSessionLocal,
                )
            )
            evt_b_translating = ws_b.receive_json()
            assert evt_b_translating["event"] == "caption.translating"
            evt_a_final = ws_a.receive_json()
            evt_b_final = ws_b.receive_json()
            assert evt_a_final["event"] == "caption.final"
            assert evt_a_final["data"]["role"] == "speaker"
            assert evt_a_final["data"]["source_language_code"] == "ta"
            assert evt_b_final["event"] == "caption.final"
            assert evt_b_final["data"]["role"] == "recipient"
            assert evt_b_final["data"]["target_language_code"] == "hi"
            assert evt_b_final["data"]["translated_text"].startswith("[hi] ")

            # 3) Duplicate finalized utterance_id is suppressed
            asyncio.run(
                pipeline.process_asr_transcript(
                    call_id=call_uuid,
                    speaker_id=uuid.UUID(person_a["user"]["id"]),
                    event=ASRTranscriptEvent(
                        utterance_id="utt-a-1",
                        sequence_number=2,
                        text="வணக்கம், நீங்கள் எப்படி இருக்கிறீர்கள்?",
                        language_code="ta",
                        is_final=True,
                        speech_final=True,
                        provider_name="sarvam:saaras:v4",
                    ),
                    translation_provider=translator,
                    session_factory=TestingSessionLocal,
                )
            )
            assert len(translator.calls) == 1

            # 4) Person B speaks Hindi -> Person A receives Tamil translation
            asyncio.run(
                pipeline.process_asr_transcript(
                    call_id=call_uuid,
                    speaker_id=uuid.UUID(person_b["user"]["id"]),
                    event=ASRTranscriptEvent(
                        utterance_id="utt-b-1",
                        sequence_number=1,
                        text="मैं बिल्कुल ठीक हूँ, धन्यवाद।",
                        language_code="hi",
                        is_final=True,
                        speech_final=True,
                        provider_name="sarvam:saaras:v4",
                    ),
                    translation_provider=translator,
                    session_factory=TestingSessionLocal,
                )
            )
            assert ws_a.receive_json()["event"] == "caption.translating"
            evt_a_from_b = ws_a.receive_json()
            assert evt_a_from_b["event"] == "caption.final"
            assert evt_a_from_b["data"]["source_language_code"] == "hi"
            assert evt_a_from_b["data"]["target_language_code"] == "ta"
            assert evt_a_from_b["data"]["translated_text"].startswith("[ta] ")
            assert ws_b.receive_json()["event"] == "caption.final"

            # 5) Person B changes caption preference mid-call from Hindi to English
            upd = client.patch(
                f"/api/v1/calls/{call_id}/captions/config",
                headers=headers_b,
                json={"caption_target_language_code": "en"},
            )
            assert upd.status_code == 200
            assert ws_a.receive_json()["event"] == "caption.settings_updated"
            assert ws_b.receive_json()["event"] == "caption.settings_updated"

            asyncio.run(
                pipeline.process_asr_transcript(
                    call_id=call_uuid,
                    speaker_id=uuid.UUID(person_a["user"]["id"]),
                    event=ASRTranscriptEvent(
                        utterance_id="utt-a-2",
                        sequence_number=3,
                        text="நன்றி",
                        language_code="ta",
                        is_final=True,
                        speech_final=True,
                        provider_name="sarvam:saaras:v4",
                    ),
                    translation_provider=translator,
                    session_factory=TestingSessionLocal,
                )
            )
            assert ws_b.receive_json()["event"] == "caption.translating"
            assert ws_a.receive_json()["event"] == "caption.final"
            evt_b_en = ws_b.receive_json()
            assert evt_b_en["data"]["target_language_code"] == "en"
            assert evt_b_en["data"]["translated_text"] == "[en] நன்றி"

            # 6) Translation failure preserves original transcript and emits caption.error
            asyncio.run(
                pipeline.process_asr_transcript(
                    call_id=call_uuid,
                    speaker_id=uuid.UUID(person_a["user"]["id"]),
                    event=ASRTranscriptEvent(
                        utterance_id="utt-a-fail",
                        sequence_number=4,
                        text="FAIL_ME",
                        language_code="ta",
                        is_final=True,
                        speech_final=True,
                        provider_name="sarvam:saaras:v4",
                    ),
                    translation_provider=translator,
                    session_factory=TestingSessionLocal,
                )
            )
            assert ws_b.receive_json()["event"] == "caption.translating"
            assert ws_a.receive_json()["event"] == "caption.final"
            err_final = ws_b.receive_json()
            assert err_final["event"] == "caption.final"
            assert err_final["data"]["translation_status"] == "failed"
            assert err_final["data"]["original_text"] == "FAIL_ME"
            assert ws_b.receive_json()["event"] == "caption.error"

    rows = db_session.scalars(
        select(CallTranscriptEntry).where(
            CallTranscriptEntry.call_session_id == call_uuid
        )
    ).all()
    assert len(rows) == 4
    assert all(row.is_simulated is False for row in rows)
