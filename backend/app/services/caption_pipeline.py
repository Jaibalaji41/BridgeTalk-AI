from collections import OrderedDict
from datetime import datetime, timezone
import logging
import time
from typing import Callable
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.db.session import SessionLocal
from app.models.call import CallParticipantState, CallSession, CallTranscriptEntry
from app.models.user import User
from app.schemas.call import (
    CallCaptionSettingsUpdate,
    CallCaptionsConfigOut,
    CallParticipantStateOut,
)
from app.services.caption_providers import (
    ASRTranscriptEvent,
    ProviderConfigurationError,
    StreamingTTSProvider,
    TextTranslationProvider,
    TranslationExecutionError,
    create_translation_provider,
    create_tts_provider,
    get_caption_provider_status,
)
from app.services.language_catalog import ensure_languages_seeded, validate_language_codes
from app.services.signaling_manager import signaling_manager
from app.services.tts_dispatcher import tts_dispatcher

logger = logging.getLogger(__name__)


class BoundedDedupeCache:
    """Thread/async-safe bounded LRU set for duplicate caption suppression."""

    def __init__(self, max_size: int = 2000) -> None:
        self._max_size = max_size
        self._items: OrderedDict[tuple, None] = OrderedDict()

    def seen_or_add(self, key: tuple) -> bool:
        if key in self._items:
            self._items.move_to_end(key)
            return True
        self._items[key] = None
        if len(self._items) > self._max_size:
            self._items.popitem(last=False)
        return False


class CaptionPipelineService:
    """
    Coordinates per-call consent, mid-call language preference updates,
    transcript deduplication, finalized translation, persistence, and
    authenticated WebSocket caption delivery.
    """

    def __init__(self) -> None:
        self._final_dedupe = BoundedDedupeCache(max_size=4000)
        self._last_partial: dict[tuple[uuid.UUID, uuid.UUID], tuple[str, str]] = {}

    def get_or_init_participant_states(
        self, db: Session, call: CallSession
    ) -> tuple[CallParticipantState, CallParticipantState]:
        ensure_languages_seeded(db)
        states = db.scalars(
            select(CallParticipantState).where(
                CallParticipantState.call_session_id == call.id
            )
        ).all()
        by_user = {s.user_id: s for s in states}

        caller_user = db.scalar(
            select(User)
            .options(joinedload(User.language_preference))
            .where(User.id == call.caller_id)
        )
        callee_user = db.scalar(
            select(User)
            .options(joinedload(User.language_preference))
            .where(User.id == call.callee_id)
        )

        created = False
        if call.caller_id not in by_user:
            caller_pref = caller_user.language_preference if caller_user else None
            caller_state = CallParticipantState(
                call_session_id=call.id,
                user_id=call.caller_id,
                speech_processing_consent=False,
                spoken_language_code=call.caller_language_code,
                caption_target_language_code=(
                    caller_pref.preferred_caption_language_code
                    if caller_pref
                    else call.caller_language_code
                ),
                captions_enabled=True,
            )
            db.add(caller_state)
            by_user[call.caller_id] = caller_state
            created = True

        if call.callee_id not in by_user:
            callee_pref = callee_user.language_preference if callee_user else None
            callee_state = CallParticipantState(
                call_session_id=call.id,
                user_id=call.callee_id,
                speech_processing_consent=False,
                spoken_language_code=call.callee_language_code,
                caption_target_language_code=(
                    callee_pref.preferred_caption_language_code
                    if callee_pref
                    else call.callee_language_code
                ),
                captions_enabled=True,
            )
            db.add(callee_state)
            by_user[call.callee_id] = callee_state
            created = True

        if created:
            db.commit()
            db.refresh(by_user[call.caller_id])
            db.refresh(by_user[call.callee_id])

        return by_user[call.caller_id], by_user[call.callee_id]

    def build_config_response(
        self, db: Session, call: CallSession, current_user: User
    ) -> CallCaptionsConfigOut:
        if current_user.id not in (call.caller_id, call.callee_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only authorized call participants can access caption settings.",
            )
        caller_state, callee_state = self.get_or_init_participant_states(db, call)
        self_state = (
            caller_state if current_user.id == call.caller_id else callee_state
        )
        peer_state = (
            callee_state if current_user.id == call.caller_id else caller_state
        )
        provider_info = get_caption_provider_status()
        return CallCaptionsConfigOut(
            call_id=call.id,
            self_state=CallParticipantStateOut.model_validate(self_state),
            peer_state=CallParticipantStateOut.model_validate(peer_state),
            **provider_info,
        )

    async def update_participant_settings(
        self,
        db: Session,
        call: CallSession,
        current_user: User,
        payload: CallCaptionSettingsUpdate,
    ) -> CallCaptionsConfigOut:
        if current_user.id not in (call.caller_id, call.callee_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only authorized call participants can update caption settings.",
            )
        if call.status in {"completed", "missed", "declined", "cancelled"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot update caption settings when call status is '{call.status}'.",
            )

        caller_state, callee_state = self.get_or_init_participant_states(db, call)
        target_state = (
            caller_state if current_user.id == call.caller_id else callee_state
        )
        peer_state = (
            callee_state if current_user.id == call.caller_id else caller_state
        )

        if payload.spoken_language_code is not None:
            lang = payload.spoken_language_code.lower()
            validate_language_codes(db, lang)
            target_state.spoken_language_code = lang

        if payload.caption_target_language_code is not None:
            lang = payload.caption_target_language_code.lower()
            validate_language_codes(db, lang)
            target_state.caption_target_language_code = lang

        if payload.captions_enabled is not None:
            target_state.captions_enabled = payload.captions_enabled

        if payload.speech_processing_consent is not None:
            target_state.speech_processing_consent = payload.speech_processing_consent
            target_state.consent_updated_at = datetime.now(timezone.utc)
            if not payload.speech_processing_consent:
                await tts_dispatcher.interrupt_recipient(
                    call.id, peer_state.user_id, reason="speaker_consent_revoked"
                )

        if payload.voice_translation_consent is not None:
            target_state.voice_translation_consent = payload.voice_translation_consent
            target_state.consent_updated_at = datetime.now(timezone.utc)
            if not payload.voice_translation_consent:
                target_state.translated_audio_enabled = False
                await tts_dispatcher.interrupt_recipient(
                    call.id, current_user.id, reason="voice_consent_revoked"
                )

        if payload.translated_audio_enabled is not None:
            if payload.translated_audio_enabled and not target_state.voice_translation_consent:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Voice translation consent must be granted before enabling translated audio.",
                )
            target_state.translated_audio_enabled = payload.translated_audio_enabled
            if not payload.translated_audio_enabled:
                await tts_dispatcher.interrupt_recipient(
                    call.id, current_user.id, reason="translated_audio_disabled"
                )

        if payload.listening_mode is not None:
            target_state.listening_mode = payload.listening_mode

        if payload.translated_audio_volume is not None:
            target_state.translated_audio_volume = payload.translated_audio_volume

        db.add(target_state)
        db.commit()
        db.refresh(target_state)

        await signaling_manager.notify_call_participants(
            call.caller_id,
            call.callee_id,
            "caption.settings_updated",
            {
                "call_id": str(call.id),
                "updated_by": str(current_user.id),
                "state": CallParticipantStateOut.model_validate(target_state).model_dump(
                    mode="json"
                ),
            },
        )

        return CallCaptionsConfigOut(
            call_id=call.id,
            self_state=CallParticipantStateOut.model_validate(target_state),
            peer_state=CallParticipantStateOut.model_validate(peer_state),
            **get_caption_provider_status(),
        )

    async def process_asr_transcript(
        self,
        call_id: uuid.UUID,
        speaker_id: uuid.UUID,
        event: ASRTranscriptEvent,
        translation_provider: TextTranslationProvider | None = None,
        tts_provider_factory: Callable[[], StreamingTTSProvider] = create_tts_provider,
        session_factory=SessionLocal,
    ) -> None:
        """
        Process a partial or finalized ASR transcript for `speaker_id`,
        translate finalized speech into the peer's preferred caption language,
        persist deduplicated finalized records, and deliver WebSocket events.
        """
        text = event.text.strip()
        if not text:
            return

        db = session_factory()
        try:
            call = db.get(CallSession, call_id)
            if call is None or call.status != "active":
                return

            caller_state, callee_state = self.get_or_init_participant_states(db, call)
            speaker_state = (
                caller_state if speaker_id == call.caller_id else callee_state
            )
            peer_state = (
                callee_state if speaker_id == call.caller_id else caller_state
            )

            # Enforce explicit per-participant speech processing consent
            if not speaker_state.speech_processing_consent:
                return

            source_lang = speaker_state.spoken_language_code
            target_lang = peer_state.caption_target_language_code

            if not event.is_final:
                partial_key = (call_id, speaker_id)
                partial_sig = (event.utterance_id, text)
                if self._last_partial.get(partial_key) == partial_sig:
                    return
                self._last_partial[partial_key] = partial_sig

                base_payload = {
                    "call_id": str(call_id),
                    "speaker_id": str(speaker_id),
                    "utterance_id": event.utterance_id,
                    "sequence_number": event.sequence_number,
                    "source_language_code": source_lang,
                    "target_language_code": target_lang,
                    "original_text": text,
                    "translated_text": None,
                    "is_final": False,
                    "translation_status": "partial",
                    "provider_name": event.provider_name,
                }
                if speaker_state.captions_enabled:
                    await signaling_manager.send_to_user(
                        speaker_id,
                        "caption.partial",
                        {**base_payload, "role": "speaker"},
                    )
                if peer_state.captions_enabled:
                    await signaling_manager.send_to_user(
                        peer_state.user_id,
                        "caption.partial",
                        {**base_payload, "role": "recipient"},
                    )
                return

            # Finalized transcript deduplication (utterance_id + normalized text bucket)
            if self._final_dedupe.seen_or_add(
                (call_id, speaker_id, event.utterance_id)
            ):
                return

            existing_row = db.scalar(
                select(CallTranscriptEntry).where(
                    CallTranscriptEntry.call_session_id == call_id,
                    CallTranscriptEntry.speaker_id == speaker_id,
                    CallTranscriptEntry.utterance_id == event.utterance_id,
                )
            )
            if existing_row is not None:
                return

            self._last_partial.pop((call_id, speaker_id), None)

            # Notify recipient immediately that translation is in progress
            if peer_state.captions_enabled and source_lang != target_lang:
                await signaling_manager.send_to_user(
                    peer_state.user_id,
                    "caption.translating",
                    {
                        "call_id": str(call_id),
                        "speaker_id": str(speaker_id),
                        "utterance_id": event.utterance_id,
                        "source_language_code": source_lang,
                        "target_language_code": target_lang,
                        "original_text": text,
                        "is_final": True,
                        "translation_status": "translating",
                    },
                )

            translated_text = text
            translation_status = "skipped_same_language"
            translation_latency_ms: int | None = None
            error_message: str | None = None
            combined_provider = event.provider_name

            if source_lang != target_lang:
                mt_start = time.monotonic()
                try:
                    translator = translation_provider or create_translation_provider()
                    translated_text = await translator.translate(
                        text=text,
                        source_language=source_lang,
                        target_language=target_lang,
                    )
                    translation_latency_ms = max(
                        1, int((time.monotonic() - mt_start) * 1000)
                    )
                    translation_status = "completed"
                    combined_provider = f"{event.provider_name}+{translator.provider_id}"
                except (ProviderConfigurationError, TranslationExecutionError) as exc:
                    translation_latency_ms = max(
                        1, int((time.monotonic() - mt_start) * 1000)
                    )
                    translated_text = ""
                    translation_status = "failed"
                    error_message = str(exc)

            should_synthesize = (
                translation_status == "completed"
                and peer_state.translated_audio_enabled
                and peer_state.voice_translation_consent
                and bool(translated_text)
            )
            tts_status = "queued" if should_synthesize else "not_requested"

            entry = CallTranscriptEntry(
                call_session_id=call_id,
                speaker_id=speaker_id,
                utterance_id=event.utterance_id,
                sequence_number=event.sequence_number,
                source_language_code=source_lang,
                target_language_code=target_lang,
                original_text=text,
                translated_text=translated_text,
                is_final=True,
                translation_status=translation_status,
                provider_name=combined_provider,
                translation_latency_ms=translation_latency_ms,
                tts_status=tts_status,
                is_simulated=False,
            )
            db.add(entry)
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
                return
            db.refresh(entry)

            common_final = {
                "id": str(entry.id),
                "call_id": str(call_id),
                "speaker_id": str(speaker_id),
                "utterance_id": entry.utterance_id,
                "sequence_number": entry.sequence_number,
                "source_language_code": source_lang,
                "target_language_code": target_lang,
                "original_text": text,
                "translated_text": translated_text,
                "is_final": True,
                "translation_status": translation_status,
                "provider_name": combined_provider,
                "translation_latency_ms": translation_latency_ms,
                "tts_status": tts_status,
                "error_message": error_message,
                "created_at": entry.created_at.isoformat(),
            }

            if speaker_state.captions_enabled:
                await signaling_manager.send_to_user(
                    speaker_id,
                    "caption.final",
                    {**common_final, "role": "speaker"},
                )

            if peer_state.captions_enabled:
                await signaling_manager.send_to_user(
                    peer_state.user_id,
                    "caption.final",
                    {**common_final, "role": "recipient"},
                )
                if error_message:
                    await signaling_manager.send_to_user(
                        peer_state.user_id,
                        "caption.error",
                        {
                            "call_id": str(call_id),
                            "utterance_id": entry.utterance_id,
                            "message": error_message,
                        },
                    )

            if should_synthesize:
                peer_user = db.scalar(
                    select(User)
                    .options(joinedload(User.language_preference))
                    .where(User.id == peer_state.user_id)
                )
                voice_gender = (
                    peer_user.language_preference.voice_gender_preference
                    if peer_user and peer_user.language_preference
                    else "neutral"
                )
                enqueued = await tts_dispatcher.enqueue_for_recipient(
                    call_id=call_id,
                    recipient_id=peer_state.user_id,
                    speaker_id=speaker_id,
                    utterance_id=event.utterance_id,
                    text=translated_text,
                    target_language_code=target_lang,
                    voice_gender=voice_gender,
                    supersedes_utterance_id=event.supersedes_utterance_id,
                    tts_provider_factory=tts_provider_factory,
                    session_factory=session_factory,
                )
                if not enqueued:
                    entry.tts_status = "no_audio_sink"
                    db.add(entry)
                    db.commit()
        finally:
            db.close()


caption_pipeline = CaptionPipelineService()
