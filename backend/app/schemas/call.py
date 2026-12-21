from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.user import UserSummaryOut

CallType = Literal["voice", "video"]
CallStatus = Literal[
    "initiated",
    "ringing",
    "active",
    "completed",
    "missed",
    "declined",
    "cancelled",
]
TranslationMode = Literal["captions_only", "voice_only", "captions_and_voice"]


class CallCreate(BaseModel):
    callee_id: uuid.UUID
    call_type: CallType = "voice"
    translation_mode: TranslationMode = "captions_and_voice"
    caller_language_code: str | None = Field(default=None, min_length=2, max_length=10)
    callee_language_code: str | None = Field(default=None, min_length=2, max_length=10)


class CallUpdate(BaseModel):
    status: CallStatus | None = None
    duration_seconds: int | None = Field(default=None, ge=0)


class CallTranscriptEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    call_session_id: uuid.UUID
    speaker_id: uuid.UUID
    utterance_id: str | None = None
    sequence_number: int | None = None
    source_language_code: str
    target_language_code: str
    original_text: str
    translated_text: str
    is_final: bool = True
    translation_status: str = "completed"
    provider_name: str | None = None
    translation_latency_ms: int | None = None
    tts_first_byte_latency_ms: int | None = None
    tts_status: str = "not_requested"
    is_simulated: bool
    created_at: datetime


class CallParticipantStateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    call_session_id: uuid.UUID
    user_id: uuid.UUID
    speech_processing_consent: bool
    voice_translation_consent: bool = False
    consent_updated_at: datetime | None = None
    spoken_language_code: str
    caption_target_language_code: str
    captions_enabled: bool
    translated_audio_enabled: bool = False
    listening_mode: str = "both"
    translated_audio_volume: float = 1.0
    updated_at: datetime


class CallCaptionSettingsUpdate(BaseModel):
    speech_processing_consent: bool | None = None
    voice_translation_consent: bool | None = None
    spoken_language_code: str | None = Field(default=None, min_length=2, max_length=10)
    caption_target_language_code: str | None = Field(
        default=None, min_length=2, max_length=10
    )
    captions_enabled: bool | None = None
    translated_audio_enabled: bool | None = None
    listening_mode: Literal["original", "translated", "both"] | None = None
    translated_audio_volume: float | None = Field(default=None, ge=0.0, le=1.5)


class CallCaptionsConfigOut(BaseModel):
    call_id: uuid.UUID
    self_state: CallParticipantStateOut
    peer_state: CallParticipantStateOut
    asr_provider: str
    translation_provider: str
    tts_provider: str = "Sarvam AI (bulbul:v4-flash)"
    asr_ready: bool
    translation_ready: bool
    tts_ready: bool = False
    supported_languages: list[str]
    provider_notes: str


class CallSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    caller_id: uuid.UUID
    callee_id: uuid.UUID
    call_type: str
    status: str
    caller_language_code: str
    callee_language_code: str
    translation_mode: str
    integration_status: str
    media_provider: str = "livekit"
    translation_status: str = "PENDING_INTEGRATION"
    livekit_room_name: str | None = None
    ring_expires_at: datetime | None = None
    accepted_at: datetime | None = None
    ended_reason: str | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None
    duration_seconds: int
    created_at: datetime
    caller: UserSummaryOut
    callee: UserSummaryOut


class LiveKitTokenOut(BaseModel):
    server_url: str
    token: str
    room_name: str
    expires_in: int
    participant_identity: str
    participant_name: str


class CallActionResponse(BaseModel):
    call: CallSessionOut
    livekit: LiveKitTokenOut | None = None
    ring_timeout_seconds: int = 45


class CallEndRequest(BaseModel):
    duration_seconds: int | None = Field(default=None, ge=0)


class CallInviteRequest(BaseModel):
    callee_id: uuid.UUID | None = None
    resend: bool = False


class CallTypeSwitchRequest(BaseModel):
    call_type: CallType

