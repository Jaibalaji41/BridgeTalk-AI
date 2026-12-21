import uuid

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.language import UserLanguagePreference
from app.models.user import User
from app.schemas.language import LanguagePreferenceUpdate
from app.schemas.user import UserProfileUpdate, UserSummaryOut
from app.services.language_catalog import ensure_languages_seeded, validate_language_codes


def to_user_summary(user: User) -> UserSummaryOut:
    spoken_code = (
        user.language_preference.spoken_language_code
        if user.language_preference is not None
        else None
    )
    return UserSummaryOut(
        id=user.id,
        username=user.username,
        full_name=user.full_name,
        avatar_url=user.avatar_url,
        bio=user.bio,
        status_message=user.status_message,
        spoken_language_code=spoken_code,
    )


def get_user_with_preferences(db: Session, user_id: uuid.UUID) -> User:
    user = db.scalar(
        select(User)
        .options(joinedload(User.language_preference))
        .where(User.id == user_id)
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )
    return user


def update_user_profile(
    db: Session, user: User, payload: UserProfileUpdate
) -> User:
    """Update profile fields for the authenticated user."""
    if payload.username is not None:
        normalized_username = payload.username.lower()
        existing = db.scalar(
            select(User).where(
                User.username == normalized_username, User.id != user.id
            )
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This username is already taken.",
            )
        user.username = normalized_username

    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.avatar_url is not None:
        user.avatar_url = payload.avatar_url
    if payload.bio is not None:
        user.bio = payload.bio.strip()
    if payload.status_message is not None:
        user.status_message = payload.status_message.strip()
    if payload.onboarding_completed is not None:
        user.onboarding_completed = payload.onboarding_completed

    db.add(user)
    db.commit()
    return get_user_with_preferences(db, user.id)


def get_or_create_language_preference(
    db: Session, user: User
) -> UserLanguagePreference:
    ensure_languages_seeded(db)
    pref = db.scalar(
        select(UserLanguagePreference).where(UserLanguagePreference.user_id == user.id)
    )
    if pref is None:
        pref = UserLanguagePreference(
            user_id=user.id,
            spoken_language_code="en",
            preferred_caption_language_code="en",
            preferred_voice_output_language_code="en",
        )
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return pref


def update_language_preference(
    db: Session, user: User, payload: LanguagePreferenceUpdate
) -> UserLanguagePreference:
    ensure_languages_seeded(db)
    spoken = payload.spoken_language_code.lower()
    caption = payload.preferred_caption_language_code.lower()
    voice_out = payload.preferred_voice_output_language_code.lower()
    validate_language_codes(db, spoken, caption, voice_out)

    pref = get_or_create_language_preference(db, user)
    pref.spoken_language_code = spoken
    pref.preferred_caption_language_code = caption
    pref.preferred_voice_output_language_code = voice_out
    pref.voice_gender_preference = payload.voice_gender_preference
    pref.auto_play_translated_audio = payload.auto_play_translated_audio
    pref.show_original_captions = payload.show_original_captions

    db.add(pref)
    db.commit()
    db.refresh(pref)
    return pref


def search_discoverable_users(
    db: Session, current_user: User, query: str = "", limit: int = 25
) -> list[UserSummaryOut]:
    """Search active BridgeTalk users by name, username, or spoken language."""
    stmt = (
        select(User)
        .options(joinedload(User.language_preference))
        .where(User.is_active.is_(True), User.id != current_user.id)
    )
    trimmed = query.strip()
    if trimmed:
        pattern = f"%{trimmed}%"
        stmt = stmt.outerjoin(UserLanguagePreference).where(
            or_(
                User.full_name.ilike(pattern),
                User.username.ilike(pattern),
                UserLanguagePreference.spoken_language_code.ilike(pattern),
            )
        )
    stmt = stmt.order_by(User.full_name.asc()).limit(min(limit, 50))
    users = db.scalars(stmt).unique().all()
    return [to_user_summary(u) for u in users]
