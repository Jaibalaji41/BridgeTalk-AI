from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.user import UserSummaryOut


class ContactCreate(BaseModel):
    contact_user_id: uuid.UUID
    nickname: str | None = Field(default=None, max_length=120)
    is_favorite: bool = False


class ContactUpdate(BaseModel):
    nickname: str | None = Field(default=None, max_length=120)
    is_favorite: bool | None = None
    is_blocked: bool | None = None


class ContactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    owner_id: uuid.UUID
    contact_user_id: uuid.UUID
    nickname: str | None = None
    is_favorite: bool
    is_blocked: bool
    created_at: datetime
    contact_user: UserSummaryOut
