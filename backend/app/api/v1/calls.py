import uuid

from fastapi import (
    APIRouter,
    Depends,
    Query,
    WebSocket,
    WebSocketDisconnect,
    status,
)
import jwt
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.core.security import decode_token
from app.db.session import get_db
from app.models.token import RevokedToken
from app.models.user import User
from app.schemas.call import (
    CallActionResponse,
    CallCaptionSettingsUpdate,
    CallCaptionsConfigOut,
    CallCreate,
    CallEndRequest,
    CallInviteRequest,
    CallSessionOut,
    CallTranscriptEntryOut,
    CallTypeSwitchRequest,
    CallUpdate,
    LiveKitTokenOut,
)
from app.services.call_service import (
    accept_call_session,
    cancel_call_session,
    create_call_session,
    end_call_session,
    get_call_captions_config,
    get_call_for_user,
    invite_callee_to_call,
    issue_participant_call_token,
    list_call_transcripts,
    list_calls_for_user,
    list_pending_incoming_calls,
    mark_call_missed,
    reject_call_session,
    switch_call_type,
    update_call_caption_settings,
    update_call_for_user,
)
from app.services.signaling_manager import signaling_manager

router = APIRouter(prefix="/calls", tags=["Calls, Signaling & LiveKit"])


@router.get(
    "",
    response_model=list[CallSessionOut],
    summary="List call history for the authenticated user",
)
def list_calls(
    call_type: str | None = Query(default=None, pattern="^(voice|video)$"),
    call_status: str | None = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CallSessionOut]:
    """Return call sessions where the current user is caller or callee."""
    return list_calls_for_user(
        db, current_user, call_type=call_type, call_status=call_status
    )


@router.get(
    "/incoming/pending",
    response_model=list[CallSessionOut],
    summary="Get active incoming ringing calls for the authenticated user",
)
def get_pending_incoming_calls(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CallSessionOut]:
    """Fetch any unaccepted incoming calls addressed to the current user."""
    return list_pending_incoming_calls(db, current_user)


@router.websocket("/ws")
async def call_signaling_websocket(
    websocket: WebSocket,
    token: str = Query(...),
    db: Session = Depends(get_db),
) -> None:
    """
    Authenticated WebSocket channel for real-time call signaling events
    (incoming, accepted, rejected, cancelled, missed, ended).
    Media audio/video NEVER passes through FastAPI — only signaling metadata.
    """
    try:
        payload = decode_token(token)
    except jwt.InvalidTokenError:
        await websocket.close(code=4401)
        return

    if payload.get("type") != "access":
        await websocket.close(code=4401)
        return

    jti = payload.get("jti")
    if jti and db.get(RevokedToken, jti) is not None:
        await websocket.close(code=4401)
        return

    subject = payload.get("sub")
    try:
        user_id = uuid.UUID(subject)
    except (TypeError, ValueError):
        await websocket.close(code=4401)
        return

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        await websocket.close(code=4401)
        return

    await signaling_manager.connect(user.id, websocket)
    try:
        await websocket.send_json(
            {"event": "signaling.connected", "data": {"user_id": str(user.id)}}
        )
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"event": "pong", "data": {}})
    except WebSocketDisconnect:
        signaling_manager.disconnect(user.id, websocket)
    except Exception:
        signaling_manager.disconnect(user.id, websocket)


@router.post(
    "",
    response_model=CallActionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a 1-to-1 call, invite callee, and issue caller LiveKit token",
)
async def create_call(
    payload: CallCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CallActionResponse:
    """Create a 1-to-1 LiveKit room call session and notify the callee."""
    return await create_call_session(db, current_user, payload)


@router.post(
    "/{call_id}/invite",
    response_model=CallActionResponse,
    summary="Send or resend a 1-to-1 call invitation to the designated callee",
)
async def invite_to_call(
    call_id: uuid.UUID,
    payload: CallInviteRequest = CallInviteRequest(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CallActionResponse:
    """Dispatch WebSocket + push invitation to the designated 1-to-1 callee."""
    return await invite_callee_to_call(db, call_id, current_user, payload.callee_id)


@router.post(
    "/{call_id}/accept",
    response_model=CallActionResponse,
    summary="Accept an incoming call and receive a short-lived LiveKit token",
)
async def accept_call(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CallActionResponse:
    """Accept an incoming call as the designated callee and mint LiveKit join token."""
    return await accept_call_session(db, call_id, current_user)


@router.post(
    "/{call_id}/reject",
    response_model=CallSessionOut,
    summary="Reject an incoming call as the designated callee",
)
async def reject_call(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CallSessionOut:
    """Decline an incoming ringing call and notify the caller."""
    return await reject_call_session(db, call_id, current_user)


@router.post(
    "/{call_id}/cancel",
    response_model=CallSessionOut,
    summary="Cancel an outgoing ringing call before answer",
)
async def cancel_call(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CallSessionOut:
    """Cancel an outgoing call while still ringing and notify the callee."""
    return await cancel_call_session(db, call_id, current_user)


@router.post(
    "/{call_id}/miss",
    response_model=CallSessionOut,
    summary="Mark an unanswered ringing call as missed",
)
async def miss_call(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CallSessionOut:
    """Record a missed call on ring timeout."""
    return await mark_call_missed(db, call_id, current_user)


@router.post(
    "/{call_id}/end",
    response_model=CallSessionOut,
    summary="End an active call and persist duration",
)
async def end_call(
    call_id: uuid.UUID,
    payload: CallEndRequest = CallEndRequest(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CallSessionOut:
    """Terminate an active call, record duration, and notify the remote participant."""
    return await end_call_session(
        db, call_id, current_user, duration_seconds=payload.duration_seconds
    )


@router.post(
    "/{call_id}/switch-type",
    response_model=CallSessionOut,
    summary="Switch an active call between voice and video",
)
async def switch_active_call_type(
    call_id: uuid.UUID,
    payload: CallTypeSwitchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CallSessionOut:
    """Upgrade or switch an active call between voice and video."""
    return await switch_call_type(db, call_id, current_user, payload.call_type)


@router.post(
    "/{call_id}/token",
    response_model=LiveKitTokenOut,
    summary="Mint a short-lived LiveKit token for an authorized call participant",
)
def get_call_livekit_token(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LiveKitTokenOut:
    """Issue a short-lived LiveKit room JWT strictly for caller_id or callee_id."""
    return issue_participant_call_token(db, call_id, current_user)


@router.get(
    "/{call_id}",
    response_model=CallSessionOut,
    summary="Get call session details (participants or admin only)",
)
def get_call(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CallSessionOut:
    """Retrieve a call session after validating participant ownership or admin role."""
    return get_call_for_user(db, call_id, current_user)


@router.patch(
    "/{call_id}",
    response_model=CallSessionOut,
    summary="Update call status or duration (participants or admin only)",
)
def update_call(
    call_id: uuid.UUID,
    payload: CallUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CallSessionOut:
    """Update call status/duration after validating participant ownership or admin role."""
    return update_call_for_user(db, call_id, current_user, payload)


@router.get(
    "/{call_id}/captions/config",
    response_model=CallCaptionsConfigOut,
    summary="Get speech consent, live caption preferences, and ASR/MT readiness",
)
def get_captions_config(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CallCaptionsConfigOut:
    """Return participant consent state, mid-call language settings, and provider status."""
    return get_call_captions_config(db, call_id, current_user)


@router.patch(
    "/{call_id}/captions/config",
    response_model=CallCaptionsConfigOut,
    summary="Update speech processing consent or mid-call caption languages",
)
async def patch_captions_config(
    call_id: uuid.UUID,
    payload: CallCaptionSettingsUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CallCaptionsConfigOut:
    """Safely update speech consent or language preferences during an active call."""
    return await update_call_caption_settings(db, call_id, current_user, payload)


@router.get(
    "/{call_id}/transcript",
    response_model=list[CallTranscriptEntryOut],
    summary="Get translated captions/transcript for a call session",
)
def get_call_transcript(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CallTranscriptEntryOut]:
    """Retrieve persisted transcript entries (labeled is_simulated when from sample/preview runs)."""
    return list_call_transcripts(db, call_id, current_user)
