from datetime import timedelta

from fastapi import HTTPException, status
from livekit.api import (
    AccessToken,
    CreateRoomRequest,
    ListRoomsRequest,
    LiveKitAPI,
    VideoGrants,
)

from app.core.config import get_settings, is_configured_value
from app.models.call import CallSession
from app.models.user import User
from app.schemas.call import LiveKitTokenOut


def is_livekit_configured() -> bool:
    """Return True when LIVEKIT_URL, LIVEKIT_API_KEY, and LIVEKIT_API_SECRET are real values."""
    settings = get_settings()
    return (
        is_configured_value(settings.LIVEKIT_URL)
        and is_configured_value(settings.LIVEKIT_API_KEY)
        and is_configured_value(settings.LIVEKIT_API_SECRET)
    )


def _livekit_http_url(url: str) -> str:
    cleaned = url.strip()
    if cleaned.startswith("wss://"):
        return "https://" + cleaned[len("wss://") :]
    if cleaned.startswith("ws://"):
        return "http://" + cleaned[len("ws://") :]
    return cleaned


async def ensure_livekit_room(room_name: str) -> None:
    """Explicitly create or verify a LiveKit room configured for 1-to-1 + worker."""
    if not is_livekit_configured():
        raise RuntimeError("LiveKit credentials are not configured.")
    settings = get_settings()
    lk = LiveKitAPI(
        url=_livekit_http_url(settings.LIVEKIT_URL),
        api_key=settings.LIVEKIT_API_KEY.strip(),
        api_secret=settings.LIVEKIT_API_SECRET.strip(),
    )
    try:
        await lk.room.create_room(
            CreateRoomRequest(
                name=room_name,
                empty_timeout=300,
                max_participants=3,
            )
        )
    finally:
        await lk.aclose()


async def verify_livekit_connection() -> tuple[bool, str]:
    """Perform a live, non-destructive RoomService.list_rooms check against LiveKit."""
    if not is_livekit_configured():
        return False, "Waiting for LIVEKIT_URL, LIVEKIT_API_KEY, and LIVEKIT_API_SECRET."
    settings = get_settings()
    lk = LiveKitAPI(
        url=_livekit_http_url(settings.LIVEKIT_URL),
        api_key=settings.LIVEKIT_API_KEY.strip(),
        api_secret=settings.LIVEKIT_API_SECRET.strip(),
    )
    try:
        resp = await lk.room.list_rooms(ListRoomsRequest())
        return True, f"Connected to LiveKit API ({len(resp.rooms)} active rooms)."
    except Exception as exc:
        return False, f"LiveKit API connection failed: {exc.__class__.__name__}: {exc}"
    finally:
        await lk.aclose()


def mint_livekit_token(call: CallSession, participant: User) -> LiveKitTokenOut:
    """
    Generate a short-lived LiveKit access token for an authorized 1-to-1 call participant.

    Security invariants:
    - Never mints tokens on the client; only the FastAPI backend holds LIVEKIT_API_SECRET.
    - Strictly enforces participant identity (caller_id or callee_id only).
    - Strictly rejects terminal call states (completed, missed, declined, cancelled).
    - Scopes VideoGrants to the single call room with short TTL.
    """
    if participant.id not in (call.caller_id, call.callee_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only authorized call participants can join this LiveKit room.",
        )

    if call.status not in {"initiated", "ringing", "active"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot join call room when call status is '{call.status}'.",
        )

    if not call.livekit_room_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Call session does not have an assigned LiveKit room.",
        )

    if not is_livekit_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "LiveKit server credentials are not configured on the backend. "
                "Set LIVEKIT_URL, LIVEKIT_API_KEY, and LIVEKIT_API_SECRET."
            ),
        )

    settings = get_settings()
    grants = VideoGrants(
        room_join=True,
        room=call.livekit_room_name,
        can_publish=True,
        can_subscribe=True,
        can_publish_data=True,
    )

    token = (
        AccessToken(
            api_key=settings.LIVEKIT_API_KEY,
            api_secret=settings.LIVEKIT_API_SECRET,
        )
        .with_identity(str(participant.id))
        .with_name(participant.full_name)
        .with_ttl(timedelta(seconds=settings.LIVEKIT_TOKEN_TTL_SECONDS))
        .with_grants(grants)
    )

    return LiveKitTokenOut(
        server_url=settings.LIVEKIT_URL,
        token=token.to_jwt(),
        room_name=call.livekit_room_name,
        expires_in=settings.LIVEKIT_TOKEN_TTL_SECONDS,
        participant_identity=str(participant.id),
        participant_name=participant.full_name,
    )
