import asyncio
from datetime import datetime, timezone
import logging
from typing import Any
import uuid

from fastapi import WebSocket

from app.db.session import SessionLocal
from app.models.call import CallSession

logger = logging.getLogger(__name__)


class CallSignalingManager:
    """
    Manages authenticated WebSocket signaling connections per user ID and
    tracks active ring-timeout timers for unanswered calls.
    """

    def __init__(self) -> None:
        self._connections: dict[uuid.UUID, set[WebSocket]] = {}
        self._timeout_tasks: dict[uuid.UUID, asyncio.Task] = {}

    async def connect(self, user_id: uuid.UUID, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.setdefault(user_id, set()).add(websocket)

    def disconnect(self, user_id: uuid.UUID, websocket: WebSocket) -> None:
        sockets = self._connections.get(user_id)
        if not sockets:
            return
        sockets.discard(websocket)
        if not sockets:
            self._connections.pop(user_id, None)

    async def send_to_user(
        self, user_id: uuid.UUID, event: str, data: dict[str, Any]
    ) -> None:
        sockets = list(self._connections.get(user_id, set()))
        if not sockets:
            return
        message = {
            "event": event,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": data,
        }
        stale: list[WebSocket] = []
        for ws in sockets:
            try:
                await ws.send_json(message)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.disconnect(user_id, ws)

    async def notify_call_participants(
        self,
        caller_id: uuid.UUID,
        callee_id: uuid.UUID,
        event: str,
        data: dict[str, Any],
    ) -> None:
        await self.send_to_user(caller_id, event, data)
        await self.send_to_user(callee_id, event, data)

    def cancel_ring_timeout(self, call_id: uuid.UUID) -> None:
        task = self._timeout_tasks.pop(call_id, None)
        if task and not task.done():
            task.cancel()

    def schedule_ring_timeout(
        self,
        call_id: uuid.UUID,
        timeout_seconds: int,
        session_factory=SessionLocal,
    ) -> None:
        self.cancel_ring_timeout(call_id)

        async def _expire_if_unanswered() -> None:
            try:
                await asyncio.sleep(timeout_seconds)
                db = session_factory()
                try:
                    call = db.get(CallSession, call_id)
                    if call is None or call.status not in {"initiated", "ringing"}:
                        return
                    now = datetime.now(timezone.utc)
                    call.status = "missed"
                    call.ended_at = now
                    call.ended_reason = "timeout_missed"
                    db.add(call)
                    db.commit()

                    await self.notify_call_participants(
                        call.caller_id,
                        call.callee_id,
                        "call.missed",
                        {
                            "call_id": str(call.id),
                            "status": call.status,
                            "ended_reason": call.ended_reason,
                        },
                    )
                finally:
                    db.close()
            except asyncio.CancelledError:
                return
            except Exception as exc:
                logger.warning("Ring timeout handler failed for %s: %s", call_id, exc)
            finally:
                self._timeout_tasks.pop(call_id, None)

        try:
            loop = asyncio.get_running_loop()
            self._timeout_tasks[call_id] = loop.create_task(_expire_if_unanswered())
        except RuntimeError:
            # No running event loop (e.g. synchronous unit test invocation)
            pass


signaling_manager = CallSignalingManager()
