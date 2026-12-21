from datetime import datetime, timezone
import uuid

from fastapi import HTTPException, status
import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.security import (
    create_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.language import UserLanguagePreference
from app.models.token import RevokedToken
from app.models.user import User
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    RegisterRequest,
    TokenPairOut,
)
from app.schemas.user import UserOut
from app.services.language_catalog import ensure_languages_seeded, validate_language_codes


def _build_token_pair(user: User) -> TokenPairOut:
    settings = get_settings()
    access_token, _, _ = create_token(
        subject=str(user.id),
        role=user.role,
        token_type="access",
    )
    refresh_token, _, _ = create_token(
        subject=str(user.id),
        role=user.role,
        token_type="refresh",
    )
    return TokenPairOut(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


def register_user(db: Session, payload: RegisterRequest) -> AuthResponse:
    """Register a new user with default language preferences and issue JWTs."""
    ensure_languages_seeded(db)
    lang_code = payload.spoken_language_code.lower()
    validate_language_codes(db, lang_code)

    existing_email = db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing_email is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    existing_username = db.scalar(
        select(User).where(User.username == payload.username.lower())
    )
    if existing_username is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This username is already taken.",
        )

    user = User(
        email=payload.email.lower(),
        username=payload.username.lower(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role="user",
        onboarding_completed=False,
    )
    db.add(user)
    db.flush()

    preference = UserLanguagePreference(
        user_id=user.id,
        spoken_language_code=lang_code,
        preferred_caption_language_code=lang_code,
        preferred_voice_output_language_code=lang_code,
    )
    db.add(preference)
    db.commit()

    refreshed = db.scalar(
        select(User)
        .options(joinedload(User.language_preference))
        .where(User.id == user.id)
    )
    assert refreshed is not None
    return AuthResponse(
        user=UserOut.model_validate(refreshed),
        tokens=_build_token_pair(refreshed),
    )


def login_user(db: Session, payload: LoginRequest) -> AuthResponse:
    """Authenticate user credentials and issue a fresh access + refresh token pair."""
    user = db.scalar(
        select(User)
        .options(joinedload(User.language_preference))
        .where(User.email == payload.email.lower())
    )
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated.",
        )

    return AuthResponse(
        user=UserOut.model_validate(user),
        tokens=_build_token_pair(user),
    )


def refresh_user_tokens(db: Session, refresh_token: str) -> TokenPairOut:
    """Validate a refresh token, revoke it (rotation), and return new tokens."""
    try:
        payload = decode_token(refresh_token)
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired.",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
        )

    if payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token provided is not a refresh token.",
        )

    jti = payload.get("jti")
    subject = payload.get("sub")
    if not jti or not subject:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed refresh token.",
        )

    if db.get(RevokedToken, jti) is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has already been revoked.",
        )

    user = db.get(User, uuid.UUID(subject))
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive.",
        )

    exp_ts = payload.get("exp")
    expires_at = (
        datetime.fromtimestamp(exp_ts, tz=timezone.utc)
        if exp_ts
        else datetime.now(timezone.utc)
    )
    db.add(RevokedToken(jti=jti, user_id=user.id, expires_at=expires_at))
    db.commit()

    return _build_token_pair(user)


def revoke_tokens_on_logout(
    db: Session,
    user: User,
    access_payload: dict,
    refresh_token: str | None = None,
) -> None:
    """Revoke the active access token (and optional refresh token) on logout."""
    access_jti = access_payload.get("jti")
    if access_jti and db.get(RevokedToken, access_jti) is None:
        exp_ts = access_payload.get("exp")
        expires_at = (
            datetime.fromtimestamp(exp_ts, tz=timezone.utc)
            if exp_ts
            else datetime.now(timezone.utc)
        )
        db.add(RevokedToken(jti=access_jti, user_id=user.id, expires_at=expires_at))

    if refresh_token:
        try:
            refresh_payload = decode_token(refresh_token)
            refresh_jti = refresh_payload.get("jti")
            if (
                refresh_jti
                and refresh_payload.get("sub") == str(user.id)
                and db.get(RevokedToken, refresh_jti) is None
            ):
                exp_ts = refresh_payload.get("exp")
                expires_at = (
                    datetime.fromtimestamp(exp_ts, tz=timezone.utc)
                    if exp_ts
                    else datetime.now(timezone.utc)
                )
                db.add(
                    RevokedToken(
                        jti=refresh_jti, user_id=user.id, expires_at=expires_at
                    )
                )
        except jwt.InvalidTokenError:
            pass

    db.commit()
