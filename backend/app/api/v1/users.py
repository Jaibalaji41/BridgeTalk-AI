import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.deps import ensure_owner_or_admin, get_current_user, require_role
from app.db.session import get_db
from app.models.user import User
from app.schemas.language import LanguagePreferenceOut, LanguagePreferenceUpdate
from app.schemas.user import (
    BlockStatusOut,
    PushTokenUpdate,
    UserOut,
    UserProfileUpdate,
    UserReportCreate,
    UserReportOut,
    UserSummaryOut,
)
from app.services.contact_service import set_user_block_status, submit_user_report
from app.services.user_service import (
    get_or_create_language_preference,
    get_user_with_preferences,
    search_discoverable_users,
    to_user_summary,
    update_language_preference,
    update_user_profile,
)

router = APIRouter(prefix="/users", tags=["Users & Preferences"])


@router.get(
    "/me",
    response_model=UserOut,
    summary="Get current user profile",
)
def get_my_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    """Return the authenticated user's profile and language preferences."""
    return UserOut.model_validate(get_user_with_preferences(db, current_user.id))


@router.patch(
    "/me",
    response_model=UserOut,
    summary="Update current user profile & onboarding status",
)
def patch_my_profile(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    """Update profile setup details for the authenticated user."""
    updated = update_user_profile(db, current_user, payload)
    return UserOut.model_validate(updated)


@router.post(
    "/me/push-token",
    status_code=200,
    summary="Register device Expo push token for incoming call notifications",
)
def register_push_token(
    payload: PushTokenUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Save the user's device push token for incoming call notifications."""
    current_user.expo_push_token = payload.expo_push_token.strip()
    current_user.push_platform = payload.platform
    db.add(current_user)
    db.commit()
    return {"registered": True, "platform": payload.platform}


@router.delete(
    "/me/push-token",
    status_code=200,
    summary="Clear device push token on logout",
)
def clear_push_token(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Remove stored push token when signing out of this device."""
    current_user.expo_push_token = None
    current_user.push_platform = None
    db.add(current_user)
    db.commit()
    return {"cleared": True}


@router.post(
    "/block/{target_user_id}",
    response_model=BlockStatusOut,
    summary="Block a user from calling or messaging you",
)
def block_user(
    target_user_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BlockStatusOut:
    """Block a BridgeTalk user so they can no longer initiate calls to you."""
    return set_user_block_status(db, current_user, target_user_id, blocked=True)


@router.post(
    "/unblock/{target_user_id}",
    response_model=BlockStatusOut,
    summary="Unblock a previously blocked user",
)
def unblock_user(
    target_user_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BlockStatusOut:
    """Remove a block restriction for a BridgeTalk user."""
    return set_user_block_status(db, current_user, target_user_id, blocked=False)


@router.post(
    "/report",
    response_model=UserReportOut,
    status_code=201,
    summary="Report a user for abuse or safety violations",
)
def report_user(
    payload: UserReportCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserReportOut:
    """Submit a user safety report and optionally block the reported user."""
    return submit_user_report(db, current_user, payload)


@router.get(
    "/me/preferences",
    response_model=LanguagePreferenceOut,
    summary="Get current user's language preferences",
)
def get_my_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LanguagePreferenceOut:
    """Return spoken, caption, and translated voice output language preferences."""
    pref = get_or_create_language_preference(db, current_user)
    return LanguagePreferenceOut.model_validate(pref)


@router.put(
    "/me/preferences",
    response_model=LanguagePreferenceOut,
    summary="Update current user's language preferences",
)
def put_my_preferences(
    payload: LanguagePreferenceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LanguagePreferenceOut:
    """Update spoken, caption, and translated voice preferences across supported languages."""
    pref = update_language_preference(db, current_user, payload)
    return LanguagePreferenceOut.model_validate(pref)


@router.get(
    "/search",
    response_model=list[UserSummaryOut],
    summary="Search discoverable BridgeTalk users",
)
def search_users(
    q: str = Query(default="", max_length=100),
    limit: int = Query(default=25, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[UserSummaryOut]:
    """Search active users by name, username, or spoken language code."""
    return search_discoverable_users(db, current_user, query=q, limit=limit)


@router.get(
    "",
    response_model=list[UserOut],
    summary="Admin: list all user accounts",
)
def admin_list_users(
    _admin_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[UserOut]:
    """List all registered users. Restricted to users with the `admin` role."""
    users = db.scalars(
        select(User)
        .options(joinedload(User.language_preference))
        .order_by(User.created_at.desc())
    ).unique().all()
    return [UserOut.model_validate(u) for u in users]


@router.get(
    "/{user_id}",
    response_model=UserSummaryOut,
    summary="Get a user's public summary profile",
)
def get_user_summary(
    user_id: uuid.UUID,
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserSummaryOut:
    """Return a user's public summary profile (excluding private email/role details)."""
    user = get_user_with_preferences(db, user_id)
    return to_user_summary(user)


@router.patch(
    "/{user_id}",
    response_model=UserOut,
    summary="Update a specific user profile (owner or admin only)",
)
def update_specific_user(
    user_id: uuid.UUID,
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    """Update a user profile by ID. Enforces strict ownership or admin role."""
    ensure_owner_or_admin(user_id, current_user)
    target = get_user_with_preferences(db, user_id)
    updated = update_user_profile(db, target, payload)
    return UserOut.model_validate(updated)
