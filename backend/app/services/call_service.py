from datetime import datetime, timedelta, timezone
import uuid

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.deps import ensure_participant_or_admin
from app.models.call import CallSession, CallTranscriptEntry
from app.models.contact import Contact
from app.models.user import User
from app.schemas.call import (
    CallActionResponse,
    CallCaptionSettingsUpdate,
    CallCaptionsConfigOut,
    CallCreate,
    CallSessionOut,
    CallTranscriptEntryOut,
    CallUpdate,
    LiveKitTokenOut,
)
from app.services.caption_pipeline import caption_pipeline
from app.services.language_catalog import ensure_languages_seeded, validate_language_codes
from app.services.livekit_audio_worker import caption_worker_manager
from app.services.livekit_service import is_livekit_configured, mint_livekit_token
from app.services.push_service import send_incoming_call_push
from app.services.signaling_manager import signaling_manager
from app.services.user_service import to_user_summary


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _call_to_out(call: CallSession) -> CallSessionOut:
    return CallSessionOut(
        id=call.id,
        caller_id=call.caller_id,
        callee_id=call.callee_id,
        call_type=call.call_type,
        status=call.status,
        caller_language_code=call.caller_language_code,
        callee_language_code=call.callee_language_code,
        translation_mode=call.translation_mode,
        integration_status=call.integration_status,
        media_provider=call.media_provider,
        translation_status=call.translation_status,
        livekit_room_name=call.livekit_room_name,
        ring_expires_at=_as_utc(call.ring_expires_at),
        accepted_at=_as_utc(call.accepted_at),
        ended_reason=call.ended_reason,
        started_at=_as_utc(call.started_at),
        ended_at=_as_utc(call.ended_at),
        duration_seconds=call.duration_seconds,
        created_at=_as_utc(call.created_at) or datetime.now(timezone.utc),
        caller=to_user_summary(call.caller),
        callee=to_user_summary(call.callee),
    )


def _load_call(db: Session, call_id: uuid.UUID) -> CallSession:
    call = db.scalar(
        select(CallSession)
        .options(
            joinedload(CallSession.caller).joinedload(User.language_preference),
            joinedload(CallSession.callee).joinedload(User.language_preference),
        )
        .where(CallSession.id == call_id)
    )
    if call is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Call session not found.",
        )
    return call


def _expire_if_ring_timed_out(db: Session, call: CallSession) -> bool:
    """Transition an expired ringing call to missed. Returns True if expired."""
    expires_at = _as_utc(call.ring_expires_at)
    if (
        call.status in {"initiated", "ringing"}
        and expires_at is not None
        and datetime.now(timezone.utc) > expires_at
    ):
        call.status = "missed"
        call.ended_at = datetime.now(timezone.utc)
        call.ended_reason = "timeout_missed"
        db.add(call)
        db.commit()
        db.refresh(call)
        signaling_manager.cancel_ring_timeout(call.id)
        return True
    return False


def list_calls_for_user(
    db: Session,
    current_user: User,
    call_type: str | None = None,
    call_status: str | None = None,
) -> list[CallSessionOut]:
    stmt = (
        select(CallSession)
        .options(
            joinedload(CallSession.caller).joinedload(User.language_preference),
            joinedload(CallSession.callee).joinedload(User.language_preference),
        )
        .where(
            or_(
                CallSession.caller_id == current_user.id,
                CallSession.callee_id == current_user.id,
            )
        )
        .order_by(CallSession.created_at.desc())
    )
    if call_type:
        stmt = stmt.where(CallSession.call_type == call_type)
    if call_status:
        stmt = stmt.where(CallSession.status == call_status)

    sessions = db.scalars(stmt).unique().all()
    for session in sessions:
        _expire_if_ring_timed_out(db, session)
    return [_call_to_out(s) for s in sessions]


def list_pending_incoming_calls(
    db: Session, current_user: User
) -> list[CallSessionOut]:
    """Return active incoming ringing calls for the current user."""
    stmt = (
        select(CallSession)
        .options(
            joinedload(CallSession.caller).joinedload(User.language_preference),
            joinedload(CallSession.callee).joinedload(User.language_preference),
        )
        .where(
            CallSession.callee_id == current_user.id,
            CallSession.status.in_(["initiated", "ringing"]),
        )
        .order_by(CallSession.created_at.desc())
    )
    sessions = db.scalars(stmt).unique().all()
    active_incoming: list[CallSessionOut] = []
    for session in sessions:
        if not _expire_if_ring_timed_out(db, session):
            active_incoming.append(_call_to_out(session))
    return active_incoming


async def create_call_session(
    db: Session, caller: User, payload: CallCreate
) -> CallActionResponse:
    """Create a 1-to-1 call session, mint caller LiveKit token, and invite callee."""
    ensure_languages_seeded(db)
    if payload.callee_id == caller.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot initiate a call with yourself.",
        )

    callee = db.scalar(
        select(User)
        .options(joinedload(User.language_preference))
        .where(User.id == payload.callee_id)
    )
    if callee is None or not callee.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Callee user not found.",
        )

    blocked = db.scalar(
        select(Contact).where(
            Contact.owner_id == callee.id,
            Contact.contact_user_id == caller.id,
            Contact.is_blocked.is_(True),
        )
    )
    if blocked is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not permitted to call this user.",
        )

    caller_loaded = db.scalar(
        select(User)
        .options(joinedload(User.language_preference))
        .where(User.id == caller.id)
    )
    assert caller_loaded is not None

    caller_lang = (
        payload.caller_language_code
        or (
            caller_loaded.language_preference.spoken_language_code
            if caller_loaded.language_preference
            else "en"
        )
    ).lower()
    callee_lang = (
        payload.callee_language_code
        or (
            callee.language_preference.spoken_language_code
            if callee.language_preference
            else "en"
        )
    ).lower()
    validate_language_codes(db, caller_lang, callee_lang)

    settings = get_settings()
    now = datetime.now(timezone.utc)
    call_id = uuid.uuid4()
    room_name = f"bt-{call_id}"

    call = CallSession(
        id=call_id,
        caller_id=caller.id,
        callee_id=callee.id,
        call_type=payload.call_type,
        status="ringing",
        caller_language_code=caller_lang,
        callee_language_code=callee_lang,
        translation_mode=payload.translation_mode,
        integration_status=(
            "LIVEKIT_READY" if is_livekit_configured() else "LIVEKIT_UNCONFIGURED"
        ),
        media_provider="livekit",
        translation_status="PENDING_INTEGRATION",
        livekit_room_name=room_name,
        ring_expires_at=now + timedelta(seconds=settings.CALL_RING_TIMEOUT_SECONDS),
        started_at=now,
    )
    db.add(call)
    db.commit()

    loaded = _load_call(db, call.id)
    caller_token = (
        mint_livekit_token(loaded, caller_loaded)
        if is_livekit_configured()
        else None
    )

    call_out = _call_to_out(loaded)
    await signaling_manager.send_to_user(
        callee.id,
        "call.incoming",
        {"call": call_out.model_dump(mode="json")},
    )
    await send_incoming_call_push(callee, caller_loaded, loaded)
    signaling_manager.schedule_ring_timeout(
        loaded.id, settings.CALL_RING_TIMEOUT_SECONDS
    )

    return CallActionResponse(
        call=call_out,
        livekit=caller_token,
        ring_timeout_seconds=settings.CALL_RING_TIMEOUT_SECONDS,
    )


async def invite_callee_to_call(
    db: Session,
    call_id: uuid.UUID,
    caller: User,
    callee_id: uuid.UUID | None = None,
) -> CallActionResponse:
    """Explicitly invite or re-invite the authorized 1-to-1 callee."""
    call = _load_call(db, call_id)
    if call.caller_id != caller.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the call initiator can send invitations for this call.",
        )

    if callee_id is not None and callee_id != call.callee_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="One-to-one calls only permit inviting the designated callee.",
        )

    if call.status not in {"initiated", "ringing"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot send invitation when call status is '{call.status}'.",
        )

    settings = get_settings()
    call.status = "ringing"
    call.ring_expires_at = datetime.now(timezone.utc) + timedelta(
        seconds=settings.CALL_RING_TIMEOUT_SECONDS
    )
    db.add(call)
    db.commit()
    loaded = _load_call(db, call.id)

    call_out = _call_to_out(loaded)
    await signaling_manager.send_to_user(
        loaded.callee_id,
        "call.incoming",
        {"call": call_out.model_dump(mode="json")},
    )
    await send_incoming_call_push(loaded.callee, loaded.caller, loaded)
    signaling_manager.schedule_ring_timeout(
        loaded.id, settings.CALL_RING_TIMEOUT_SECONDS
    )

    return CallActionResponse(
        call=call_out,
        livekit=mint_livekit_token(loaded, caller) if is_livekit_configured() else None,
        ring_timeout_seconds=settings.CALL_RING_TIMEOUT_SECONDS,
    )


async def accept_call_session(
    db: Session, call_id: uuid.UUID, callee: User
) -> CallActionResponse:
    """Accept an incoming ringing call and return a short-lived LiveKit token."""
    call = _load_call(db, call_id)
    if call.callee_id != callee.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the invited callee can accept this call.",
        )

    if _expire_if_ring_timed_out(db, call):
        await signaling_manager.notify_call_participants(
            call.caller_id,
            call.callee_id,
            "call.missed",
            {"call_id": str(call.id), "status": "missed", "ended_reason": "timeout_missed"},
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Call invitation expired before it was accepted.",
        )

    if call.status not in {"initiated", "ringing"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot accept call in '{call.status}' state.",
        )

    now = datetime.now(timezone.utc)
    call.status = "active"
    call.accepted_at = now
    call.started_at = now
    db.add(call)
    db.commit()
    signaling_manager.cancel_ring_timeout(call.id)

    loaded = _load_call(db, call.id)
    callee_token = mint_livekit_token(loaded, callee)
    call_out = _call_to_out(loaded)

    await signaling_manager.send_to_user(
        loaded.caller_id,
        "call.accepted",
        {"call": call_out.model_dump(mode="json")},
    )

    return CallActionResponse(
        call=call_out,
        livekit=callee_token,
        ring_timeout_seconds=get_settings().CALL_RING_TIMEOUT_SECONDS,
    )


async def reject_call_session(
    db: Session, call_id: uuid.UUID, callee: User
) -> CallSessionOut:
    """Reject an incoming ringing call as the callee."""
    call = _load_call(db, call_id)
    if call.callee_id != callee.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the invited callee can reject this call.",
        )
    if call.status not in {"initiated", "ringing"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot reject call in '{call.status}' state.",
        )

    call.status = "declined"
    call.ended_at = datetime.now(timezone.utc)
    call.ended_reason = "rejected"
    db.add(call)
    db.commit()
    signaling_manager.cancel_ring_timeout(call.id)

    loaded = _load_call(db, call.id)
    call_out = _call_to_out(loaded)
    await signaling_manager.send_to_user(
        loaded.caller_id,
        "call.rejected",
        {"call": call_out.model_dump(mode="json")},
    )
    return call_out


async def cancel_call_session(
    db: Session, call_id: uuid.UUID, caller: User
) -> CallSessionOut:
    """Cancel an outgoing ringing call before the callee answers."""
    call = _load_call(db, call_id)
    if call.caller_id != caller.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the call initiator can cancel a ringing call.",
        )
    if call.status not in {"initiated", "ringing"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot cancel call in '{call.status}' state.",
        )

    call.status = "cancelled"
    call.ended_at = datetime.now(timezone.utc)
    call.ended_reason = "cancelled"
    db.add(call)
    db.commit()
    signaling_manager.cancel_ring_timeout(call.id)

    loaded = _load_call(db, call.id)
    call_out = _call_to_out(loaded)
    await signaling_manager.send_to_user(
        loaded.callee_id,
        "call.cancelled",
        {"call": call_out.model_dump(mode="json")},
    )
    return call_out


async def mark_call_missed(
    db: Session, call_id: uuid.UUID, current_user: User
) -> CallSessionOut:
    """Mark an unanswered ringing call as missed on timeout."""
    call = _load_call(db, call_id)
    ensure_participant_or_admin((call.caller_id, call.callee_id), current_user)
    if call.status not in {"initiated", "ringing"}:
        return _call_to_out(call)

    call.status = "missed"
    call.ended_at = datetime.now(timezone.utc)
    call.ended_reason = "timeout_missed"
    db.add(call)
    db.commit()
    signaling_manager.cancel_ring_timeout(call.id)

    loaded = _load_call(db, call.id)
    call_out = _call_to_out(loaded)
    await signaling_manager.notify_call_participants(
        loaded.caller_id,
        loaded.callee_id,
        "call.missed",
        {"call": call_out.model_dump(mode="json")},
    )
    return call_out


async def end_call_session(
    db: Session,
    call_id: uuid.UUID,
    current_user: User,
    duration_seconds: int | None = None,
) -> CallSessionOut:
    """End an active call, compute duration, and notify the peer."""
    call = _load_call(db, call_id)
    ensure_participant_or_admin((call.caller_id, call.callee_id), current_user)

    if call.status in {"completed", "missed", "declined", "cancelled"}:
        return _call_to_out(call)

    now = datetime.now(timezone.utc)
    signaling_manager.cancel_ring_timeout(call.id)
    await caption_worker_manager.stop_call(call.id)

    if call.status in {"initiated", "ringing"}:
        # Ending while still ringing behaves as cancelled (by caller) or missed
        if current_user.id == call.caller_id:
            call.status = "cancelled"
            call.ended_reason = "cancelled"
        else:
            call.status = "declined"
            call.ended_reason = "rejected"
        call.ended_at = now
        call.duration_seconds = 0
    else:
        call.status = "completed"
        call.ended_at = now
        call.ended_reason = "completed"
        accepted_utc = _as_utc(call.accepted_at) or _as_utc(call.started_at)
        computed = (
            max(0, int((now - accepted_utc).total_seconds())) if accepted_utc else 0
        )
        call.duration_seconds = (
            duration_seconds if duration_seconds is not None else computed
        )

    db.add(call)
    db.commit()

    loaded = _load_call(db, call.id)
    call_out = _call_to_out(loaded)
    await signaling_manager.notify_call_participants(
        loaded.caller_id,
        loaded.callee_id,
        "call.ended",
        {"call": call_out.model_dump(mode="json")},
    )
    return call_out


async def switch_call_type(
    db: Session,
    call_id: uuid.UUID,
    current_user: User,
    new_call_type: str,
) -> CallSessionOut:
    """Switch an active call between voice and video and notify both participants."""
    call = _load_call(db, call_id)
    if current_user.id not in (call.caller_id, call.callee_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only authorized call participants can switch call type.",
        )
    if call.status != "active":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot switch call type when call status is '{call.status}'.",
        )
    call.call_type = new_call_type
    db.add(call)
    db.commit()
    loaded = _load_call(db, call.id)
    call_out = _call_to_out(loaded)
    await signaling_manager.notify_call_participants(
        loaded.caller_id,
        loaded.callee_id,
        "call.type_switched",
        {"call": call_out.model_dump(mode="json")},
    )
    return call_out


def get_call_captions_config(
    db: Session, call_id: uuid.UUID, current_user: User
) -> CallCaptionsConfigOut:
    call = _load_call(db, call_id)
    return caption_pipeline.build_config_response(db, call, current_user)


async def update_call_caption_settings(
    db: Session,
    call_id: uuid.UUID,
    current_user: User,
    payload: CallCaptionSettingsUpdate,
) -> CallCaptionsConfigOut:
    call = _load_call(db, call_id)
    result = await caption_pipeline.update_participant_settings(
        db, call, current_user, payload
    )
    await caption_worker_manager.sync_call(db, call)
    return result


def issue_participant_call_token(
    db: Session, call_id: uuid.UUID, current_user: User
) -> LiveKitTokenOut:
    """Mint a short-lived LiveKit token strictly for an authorized participant."""
    call = _load_call(db, call_id)
    if _expire_if_ring_timed_out(db, call):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Call invitation expired.",
        )
    return mint_livekit_token(call, current_user)


def get_call_for_user(
    db: Session, call_id: uuid.UUID, current_user: User
) -> CallSessionOut:
    call = _load_call(db, call_id)
    ensure_participant_or_admin((call.caller_id, call.callee_id), current_user)
    _expire_if_ring_timed_out(db, call)
    return _call_to_out(call)


def update_call_for_user(
    db: Session, call_id: uuid.UUID, current_user: User, payload: CallUpdate
) -> CallSessionOut:
    call = _load_call(db, call_id)
    ensure_participant_or_admin((call.caller_id, call.callee_id), current_user)

    if payload.status is not None:
        call.status = payload.status
        if payload.status in {"completed", "missed", "declined", "cancelled"}:
            call.ended_at = datetime.now(timezone.utc)
            signaling_manager.cancel_ring_timeout(call.id)
    if payload.duration_seconds is not None:
        call.duration_seconds = payload.duration_seconds

    db.add(call)
    db.commit()
    db.refresh(call)
    return _call_to_out(call)


def list_call_transcripts(
    db: Session, call_id: uuid.UUID, current_user: User
) -> list[CallTranscriptEntryOut]:
    call = db.get(CallSession, call_id)
    if call is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Call session not found.",
        )
    ensure_participant_or_admin((call.caller_id, call.callee_id), current_user)

    entries = db.scalars(
        select(CallTranscriptEntry)
        .where(CallTranscriptEntry.call_session_id == call_id)
        .order_by(CallTranscriptEntry.created_at.asc())
    ).all()
    return [CallTranscriptEntryOut.model_validate(e) for e in entries]
