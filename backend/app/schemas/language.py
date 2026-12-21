from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field


class LanguageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str
    native_name: str
    script: str
    region_hint: str | None = None
    is_asr_supported: bool
    is_tts_supported: bool
    is_active: bool


class LanguagePreferenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    spoken_language_code: str
    preferred_caption_language_code: str
    preferred_voice_output_language_code: str
    voice_gender_preference: str
    auto_play_translated_audio: bool
    show_original_captions: bool
    updated_at: datetime


class LanguagePreferenceUpdate(BaseModel):
    spoken_language_code: str = Field(..., min_length=2, max_length=10)
    preferred_caption_language_code: str = Field(..., min_length=2, max_length=10)
    preferred_voice_output_language_code: str = Field(..., min_length=2, max_length=10)
    voice_gender_preference: Literal["neutral", "female", "male"] = "neutral"
    auto_play_translated_audio: bool = True
    show_original_captions: bool = True
