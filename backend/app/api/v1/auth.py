from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_current_user_token_payload
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    LogoutRequest,
    LogoutResponse,
    RefreshTokenRequest,
    RegisterRequest,
    TokenPairOut,
)
from app.schemas.user import UserOut
from app.services.auth_service import (
    login_user,
    refresh_user_tokens,
    register_user,
    revoke_tokens_on_logout,
)
from app.services.user_service import get_user_with_preferences

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new BridgeTalk AI account",
)
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
) -> AuthResponse:
    """Create a user account, initialize default language preferences, and issue JWT tokens."""
    return register_user(db, payload)


@router.post(
    "/login",
    response_model=AuthResponse,
    summary="Authenticate and issue access/refresh tokens",
)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> AuthResponse:
    """Authenticate with email and password to obtain JWT access and refresh tokens."""
    return login_user(db, payload)


@router.post(
    "/refresh",
    response_model=TokenPairOut,
    summary="Rotate refresh token for a new token pair",
)
def refresh(
    payload: RefreshTokenRequest,
    db: Session = Depends(get_db),
) -> TokenPairOut:
    """Exchange a valid unrevoked refresh token for a new access and refresh token pair."""
    return refresh_user_tokens(db, payload.refresh_token)


@router.post(
    "/logout",
    response_model=LogoutResponse,
    summary="Revoke active tokens on logout",
)
def logout(
    payload: LogoutRequest = LogoutRequest(),
    current_user: User = Depends(get_current_user),
    token_payload: dict = Depends(get_current_user_token_payload),
    db: Session = Depends(get_db),
) -> LogoutResponse:
    """Revoke the caller's current access token and optional refresh token."""
    revoke_tokens_on_logout(db, current_user, token_payload, payload.refresh_token)
    return LogoutResponse(
        message="Successfully logged out and revoked active tokens.",
        revoked=True,
    )


@router.get(
    "/me",
    response_model=UserOut,
    summary="Get authenticated session user",
)
def get_auth_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    """Return the authenticated user's account and language preferences."""
    user = get_user_with_preferences(db, current_user.id)
    return UserOut.model_validate(user)
