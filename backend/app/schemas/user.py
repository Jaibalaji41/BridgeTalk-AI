from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.language import LanguagePreferenceOut


class UserSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    username: str
    full_name: str
    avatar_url: str | None = None
    bio: str | None = None
    status_message: str | None = None
    spoken_language_code: str | None = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    username: str
    full_name: str
    role: str
    avatar_url: str | None = None
    bio: str | None = None
    status_message: str | None = None
    is_active: bool
    onboarding_completed: bool
    created_at: datetime
    updated_at: datetime
    language_preference: LanguagePreferenceOut | None = None


class UserProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    username: str | None = Field(
        default=None, min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$"
    )
    avatar_url: str | None = Field(default=None, max_length=500)
    bio: str | None = Field(default=None, max_length=280)
    status_message: str | None = Field(default=None, max_length=120)
    onboarding_completed: bool | None = None


class PushTokenUpdate(BaseModel):
    expo_push_token: str = Field(..., min_length=10, max_length=255)
    platform: str = Field(default="android", pattern=r"^(android|ios|web)$")


class BlockStatusOut(BaseModel):
    user_id: uuid.UUID
    is_blocked: bool


class UserReportCreate(BaseModel):
    reported_user_id: uuid.UUID
    call_session_id: uuid.UUID | None = None
    reason: str = Field(..., min_length=3, max_length=64)
    details: str | None = Field(default=None, max_length=1000)
    also_block: bool = True


class UserReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    reporter_id: uuid.UUID
    reported_user_id: uuid.UUID
    call_session_id: uuid.UUID | None = None
    reason: str
    details: str | None = None
    status: str
    created_at: datetime

