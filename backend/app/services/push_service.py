import logging
from typing import Any

import httpx

from app.core.config import get_settings
from app.models.call import CallSession
from app.models.user import User

logger = logging.getLogger(__name__)

EXPO_PUSH_ENDPOINT = "https://exp.host/--/api/v2/push/send"


async def send_incoming_call_push(
    callee: User,
    caller: User,
    call: CallSession,
) -> bool:
    """
    Dispatch a high-priority Expo Push Notification to wake the callee's Android/iOS device
    for an incoming 1-to-1 call. Fails gracefully without blocking WebSocket signaling.
    """
    if not callee.expo_push_token:
        return False

    settings = get_settings()
    headers: dict[str, str] = {
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    if settings.EXPO_PUSH_ACCESS_TOKEN.strip():
        headers["Authorization"] = f"Bearer {settings.EXPO_PUSH_ACCESS_TOKEN.strip()}"

    call_label = "Video Call" if call.call_type == "video" else "Voice Call"
    payload: dict[str, Any] = {
        "to": callee.expo_push_token,
        "title": f"Incoming {call_label}",
        "body": f"{caller.full_name} is calling you on BridgeTalk AI",
        "sound": "default",
        "priority": "high",
        "channelId": "incoming-calls",
        "categoryId": "INCOMING_CALL",
        "data": {
            "type": "incoming_call",
            "call_id": str(call.id),
            "call_type": call.call_type,
            "caller_id": str(caller.id),
            "caller_name": caller.full_name,
            "caller_language_code": call.caller_language_code,
            "callee_language_code": call.callee_language_code,
            "livekit_room_name": call.livekit_room_name,
            "ring_expires_at": (
                call.ring_expires_at.isoformat() if call.ring_expires_at else None
            ),
        },
    }

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.post(
                EXPO_PUSH_ENDPOINT, json=payload, headers=headers
            )
            if response.status_code >= 400:
                logger.warning(
                    "Expo push dispatch returned %s: %s",
                    response.status_code,
                    response.text,
                )
                return False
            return True
    except Exception as exc:
        logger.warning("Expo push dispatch failed: %s", exc)
        return False
