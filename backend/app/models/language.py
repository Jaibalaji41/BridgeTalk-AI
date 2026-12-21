from datetime import datetime, timezone
import uuid

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Language(Base):
    """Supported communication language catalog."""

    __tablename__ = "languages"

    code: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    native_name: Mapped[str] = mapped_column(String(64), nullable=False)
    script: Mapped[str] = mapped_column(String(64), nullable=False)
    region_hint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_asr_supported: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    is_tts_supported: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class UserLanguagePreference(Base):
    """Per-user spoken, caption, and translated voice output preferences."""

    __tablename__ = "user_language_preferences"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    spoken_language_code: Mapped[str] = mapped_column(
        String(10), ForeignKey("languages.code"), nullable=False, default="en"
    )
    preferred_caption_language_code: Mapped[str] = mapped_column(
        String(10), ForeignKey("languages.code"), nullable=False, default="en"
    )
    preferred_voice_output_language_code: Mapped[str] = mapped_column(
        String(10), ForeignKey("languages.code"), nullable=False, default="en"
    )
    voice_gender_preference: Mapped[str] = mapped_column(
        String(20), nullable=False, default="neutral"
    )
    auto_play_translated_audio: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    show_original_captions: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    user: Mapped["User"] = relationship("User", back_populates="language_preference")
    spoken_language: Mapped["Language"] = relationship(
        "Language", foreign_keys=[spoken_language_code]
    )
    caption_language: Mapped["Language"] = relationship(
        "Language", foreign_keys=[preferred_caption_language_code]
    )
    voice_output_language: Mapped["Language"] = relationship(
        "Language", foreign_keys=[preferred_voice_output_language_code]
    )
