from datetime import datetime, timezone
import uuid

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class CallSession(Base):
    """Voice or video call metadata and translation session configuration."""

    __tablename__ = "call_sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    caller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    callee_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    call_type: Mapped[str] = mapped_column(String(16), nullable=False)  # voice | video
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="initiated"
    )  # initiated | ringing | active | completed | missed | declined | cancelled
    caller_language_code: Mapped[str] = mapped_column(
        String(10), ForeignKey("languages.code"), nullable=False
    )
    callee_language_code: Mapped[str] = mapped_column(
        String(10), ForeignKey("languages.code"), nullable=False
    )
    translation_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default="captions_and_voice"
    )
    integration_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="LIVEKIT_READY"
    )
    media_provider: Mapped[str] = mapped_column(
        String(32), nullable=False, default="livekit"
    )
    translation_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="PENDING_INTEGRATION"
    )
    livekit_room_name: Mapped[str | None] = mapped_column(
        String(120), unique=True, index=True, nullable=True
    )
    ring_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    ended_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    caller: Mapped["User"] = relationship("User", foreign_keys=[caller_id])
    callee: Mapped["User"] = relationship("User", foreign_keys=[callee_id])
    transcripts: Mapped[list["CallTranscriptEntry"]] = relationship(
        "CallTranscriptEntry",
        back_populates="call_session",
        cascade="all, delete-orphan",
        order_by="CallTranscriptEntry.created_at",
    )


class CallTranscriptEntry(Base):
    """Caption/translation entry associated with a call session."""

    __tablename__ = "call_transcript_entries"
    __table_args__ = (
        UniqueConstraint(
            "call_session_id",
            "speaker_id",
            "utterance_id",
            name="uq_call_speaker_utterance",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    call_session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("call_sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    speaker_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    utterance_id: Mapped[str | None] = mapped_column(
        String(128), index=True, nullable=True
    )
    sequence_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_language_code: Mapped[str] = mapped_column(
        String(10), ForeignKey("languages.code"), nullable=False
    )
    target_language_code: Mapped[str] = mapped_column(
        String(10), ForeignKey("languages.code"), nullable=False
    )
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    translated_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_final: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    translation_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="completed"
    )
    provider_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    translation_latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tts_first_byte_latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tts_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="not_requested"
    )
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    call_session: Mapped["CallSession"] = relationship(
        "CallSession", back_populates="transcripts"
    )
    speaker: Mapped["User"] = relationship("User", foreign_keys=[speaker_id])


class CallParticipantState(Base):
    """Per-call participant consent and mid-call caption/language preferences."""

    __tablename__ = "call_participant_states"
    __table_args__ = (
        UniqueConstraint(
            "call_session_id",
            "user_id",
            name="uq_call_participant_state",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    call_session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("call_sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    speech_processing_consent: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    consent_updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    spoken_language_code: Mapped[str] = mapped_column(
        String(10), ForeignKey("languages.code"), nullable=False, default="en"
    )
    caption_target_language_code: Mapped[str] = mapped_column(
        String(10), ForeignKey("languages.code"), nullable=False, default="en"
    )
    captions_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    voice_translation_consent: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    translated_audio_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    listening_mode: Mapped[str] = mapped_column(
        String(20), nullable=False, default="both"
    )  # original | translated | both
    translated_audio_volume: Mapped[float] = mapped_column(
        Float, nullable=False, default=1.0
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    call_session: Mapped["CallSession"] = relationship("CallSession")
    user: Mapped["User"] = relationship("User", foreign_keys=[user_id])
