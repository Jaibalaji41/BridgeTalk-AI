"""
Per-recipient streaming TTS dispatcher with segment synchronization,
correction cancellation, overlapping-speech queue management, and latency tracking.
"""

import asyncio
from collections import deque
from dataclasses import dataclass, field
import logging
import time
from typing import Awaitable, Callable
import uuid

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.call import CallTranscriptEntry
from app.services.caption_providers import (
    ProviderConfigurationError,
    StreamingTTSProvider,
    TTSExecutionError,
    create_tts_provider,
)
from app.services.signaling_manager import signaling_manager

logger = logging.getLogger(__name__)

AudioFrameSink = Callable[[uuid.UUID, bytes, asyncio.Event], Awaitable[None]]

FRAME_SAMPLE_RATE = 16000
FRAME_CHANNELS = 1
FRAME_BYTES_PER_SAMPLE = 2
FRAME_SAMPLES_20MS = 320  # 16000 * 0.02
FRAME_BYTES_20MS = FRAME_SAMPLES_20MS * FRAME_CHANNELS * FRAME_BYTES_PER_SAMPLE  # 640 bytes
MAX_QUEUED_SEGMENTS_PER_RECIPIENT = 2


@dataclass
class TTSSegmentJob:
    call_id: uuid.UUID
    recipient_id: uuid.UUID
    speaker_id: uuid.UUID
    utterance_id: str
    text: str
    target_language_code: str
    voice_gender: str = "neutral"
    tts_provider_factory: Callable[[], StreamingTTSProvider] = create_tts_provider
    enqueued_monotonic: float = field(default_factory=time.monotonic)
    cancel_event: asyncio.Event = field(default_factory=asyncio.Event)


class RecipientTTSChannel:
    """Manages ordered playback, interruption, and cancellation for one call recipient."""

    def __init__(
        self,
        call_id: uuid.UUID,
        recipient_id: uuid.UUID,
        frame_sink: AudioFrameSink,
        tts_provider_factory: Callable[[], StreamingTTSProvider] = create_tts_provider,
        session_factory=SessionLocal,
    ) -> None:
        self.call_id = call_id
        self.recipient_id = recipient_id
        self._frame_sink = frame_sink
        self._tts_provider_factory = tts_provider_factory
        self._session_factory = session_factory

        self._queue: deque[TTSSegmentJob] = deque()
        self._active_job: TTSSegmentJob | None = None
        self._worker_task: asyncio.Task | None = None
        self._lock = asyncio.Lock()
        self._closed = False

    async def enqueue(
        self,
        job: TTSSegmentJob,
        supersedes_utterance_id: str | None = None,
    ) -> None:
        if self._closed:
            return

        async with self._lock:
            # Cancel any matching or superseded utterance in queue or active playback
            target_cancel_ids = {job.utterance_id}
            if supersedes_utterance_id:
                target_cancel_ids.add(supersedes_utterance_id)

            if self._active_job and self._active_job.utterance_id in target_cancel_ids:
                self._active_job.cancel_event.set()
                await self._emit_cancelled(self._active_job, "source_corrected")

            kept: deque[TTSSegmentJob] = deque()
            for q_job in self._queue:
                if q_job.utterance_id in target_cancel_ids:
                    q_job.cancel_event.set()
                    await self._emit_cancelled(q_job, "source_corrected")
                else:
                    kept.append(q_job)
            self._queue = kept

            # Bound queue length so overlapping speech stays real-time
            while len(self._queue) >= MAX_QUEUED_SEGMENTS_PER_RECIPIENT:
                dropped = self._queue.popleft()
                dropped.cancel_event.set()
                await self._emit_cancelled(dropped, "superseded_by_newer_speech")

            self._queue.append(job)

            if self._worker_task is None or self._worker_task.done():
                self._worker_task = asyncio.create_task(self._drain_queue())

    async def interrupt(self, reason: str = "interrupted") -> None:
        async with self._lock:
            if self._active_job is not None:
                self._active_job.cancel_event.set()
                await self._emit_cancelled(self._active_job, reason)
            while self._queue:
                q_job = self._queue.popleft()
                q_job.cancel_event.set()
                await self._emit_cancelled(q_job, reason)

    async def close(self) -> None:
        self._closed = True
        await self.interrupt(reason="call_ended")
        if self._worker_task and not self._worker_task.done():
            self._worker_task.cancel()

    async def _drain_queue(self) -> None:
        while not self._closed:
            async with self._lock:
                if not self._queue:
                    self._active_job = None
                    return
                job = self._queue.popleft()
                self._active_job = job

            if job.cancel_event.is_set():
                continue

            await self._process_job(job)

            async with self._lock:
                if self._active_job is job:
                    self._active_job = None

    async def _process_job(self, job: TTSSegmentJob) -> None:
        await signaling_manager.send_to_user(
            self.recipient_id,
            "tts.synthesizing",
            {
                "call_id": str(job.call_id),
                "recipient_id": str(job.recipient_id),
                "speaker_id": str(job.speaker_id),
                "utterance_id": job.utterance_id,
                "target_language_code": job.target_language_code,
            },
        )

        try:
            provider = job.tts_provider_factory()
        except ProviderConfigurationError as exc:
            await self._record_error(job, str(exc))
            return

        first_byte_ms: int | None = None
        total_bytes = 0
        pcm_buffer = bytearray()

        try:
            async for chunk in provider.synthesize_stream(
                text=job.text,
                language_code=job.target_language_code,
                voice_gender=job.voice_gender,
                cancel_event=job.cancel_event,
            ):
                if job.cancel_event.is_set() or self._closed:
                    break
                if not chunk:
                    continue

                if first_byte_ms is None:
                    first_byte_ms = max(
                        1, int((time.monotonic() - job.enqueued_monotonic) * 1000)
                    )
                    await signaling_manager.send_to_user(
                        self.recipient_id,
                        "tts.playing",
                        {
                            "call_id": str(job.call_id),
                            "recipient_id": str(job.recipient_id),
                            "speaker_id": str(job.speaker_id),
                            "utterance_id": job.utterance_id,
                            "target_language_code": job.target_language_code,
                            "first_audio_latency_ms": first_byte_ms,
                        },
                    )

                pcm_buffer.extend(chunk)
                while len(pcm_buffer) >= FRAME_BYTES_20MS:
                    if job.cancel_event.is_set() or self._closed:
                        break
                    frame_bytes = bytes(pcm_buffer[:FRAME_BYTES_20MS])
                    del pcm_buffer[:FRAME_BYTES_20MS]
                    await self._frame_sink(
                        self.recipient_id, frame_bytes, job.cancel_event
                    )
                    total_bytes += len(frame_bytes)

            # Flush trailing partial 20ms frame padded with silence
            if (
                len(pcm_buffer) > 0
                and not job.cancel_event.is_set()
                and not self._closed
            ):
                remainder = bytes(pcm_buffer).ljust(FRAME_BYTES_20MS, b"\x00")
                await self._frame_sink(self.recipient_id, remainder, job.cancel_event)
                total_bytes += len(remainder)

            if job.cancel_event.is_set():
                self._update_entry_tts_metrics(job, first_byte_ms, "cancelled")
                return

            total_duration_ms = int(
                (total_bytes / (FRAME_SAMPLE_RATE * FRAME_CHANNELS * FRAME_BYTES_PER_SAMPLE))
                * 1000
            )
            self._update_entry_tts_metrics(job, first_byte_ms, "completed")
            await signaling_manager.send_to_user(
                self.recipient_id,
                "tts.completed",
                {
                    "call_id": str(job.call_id),
                    "recipient_id": str(job.recipient_id),
                    "speaker_id": str(job.speaker_id),
                    "utterance_id": job.utterance_id,
                    "first_audio_latency_ms": first_byte_ms,
                    "total_duration_ms": total_duration_ms,
                },
            )
        except TTSExecutionError as exc:
            await self._record_error(job, str(exc))
        except asyncio.CancelledError:
            self._update_entry_tts_metrics(job, first_byte_ms, "cancelled")
            raise
        except Exception as exc:
            await self._record_error(job, f"Translated audio synthesis failed: {exc}")

    async def _emit_cancelled(self, job: TTSSegmentJob, reason: str) -> None:
        await signaling_manager.send_to_user(
            self.recipient_id,
            "tts.cancelled",
            {
                "call_id": str(job.call_id),
                "recipient_id": str(job.recipient_id),
                "utterance_id": job.utterance_id,
                "reason": reason,
            },
        )

    async def _record_error(self, job: TTSSegmentJob, message: str) -> None:
        self._update_entry_tts_metrics(job, None, "failed")
        await signaling_manager.send_to_user(
            self.recipient_id,
            "tts.error",
            {
                "call_id": str(job.call_id),
                "recipient_id": str(job.recipient_id),
                "utterance_id": job.utterance_id,
                "message": message,
            },
        )

    def _update_entry_tts_metrics(
        self, job: TTSSegmentJob, first_byte_ms: int | None, status: str
    ) -> None:
        db = self._session_factory()
        try:
            row = db.scalar(
                select(CallTranscriptEntry).where(
                    CallTranscriptEntry.call_session_id == job.call_id,
                    CallTranscriptEntry.speaker_id == job.speaker_id,
                    CallTranscriptEntry.utterance_id == job.utterance_id,
                )
            )
            if row is not None:
                row.tts_status = status
                if first_byte_ms is not None:
                    row.tts_first_byte_latency_ms = first_byte_ms
                db.add(row)
                db.commit()
        except Exception as exc:
            logger.debug("Failed updating TTS latency metrics: %s", exc)
        finally:
            db.close()


class CallTTSDispatcher:
    """Coordinates RecipientTTSChannel instances across active calls."""

    def __init__(self) -> None:
        self._channels: dict[tuple[uuid.UUID, uuid.UUID], RecipientTTSChannel] = {}
        self._sinks: dict[uuid.UUID, AudioFrameSink] = {}

    def register_call_sink(self, call_id: uuid.UUID, sink: AudioFrameSink) -> None:
        self._sinks[call_id] = sink

    def unregister_call_sink(self, call_id: uuid.UUID) -> None:
        self._sinks.pop(call_id, None)

    async def enqueue_for_recipient(
        self,
        call_id: uuid.UUID,
        recipient_id: uuid.UUID,
        speaker_id: uuid.UUID,
        utterance_id: str,
        text: str,
        target_language_code: str,
        voice_gender: str = "neutral",
        supersedes_utterance_id: str | None = None,
        tts_provider_factory: Callable[[], StreamingTTSProvider] = create_tts_provider,
        session_factory=SessionLocal,
    ) -> bool:
        sink = self._sinks.get(call_id)
        if sink is None:
            return False

        key = (call_id, recipient_id)
        channel = self._channels.get(key)
        if channel is None:
            channel = RecipientTTSChannel(
                call_id=call_id,
                recipient_id=recipient_id,
                frame_sink=sink,
                tts_provider_factory=tts_provider_factory,
                session_factory=session_factory,
            )
            self._channels[key] = channel

        await channel.enqueue(
            TTSSegmentJob(
                call_id=call_id,
                recipient_id=recipient_id,
                speaker_id=speaker_id,
                utterance_id=utterance_id,
                text=text,
                target_language_code=target_language_code,
                voice_gender=voice_gender,
                tts_provider_factory=tts_provider_factory,
            ),
            supersedes_utterance_id=supersedes_utterance_id,
        )
        return True

    async def interrupt_recipient(
        self, call_id: uuid.UUID, recipient_id: uuid.UUID, reason: str = "interrupted"
    ) -> None:
        channel = self._channels.get((call_id, recipient_id))
        if channel is not None:
            await channel.interrupt(reason=reason)

    async def stop_call(self, call_id: uuid.UUID) -> None:
        keys = [k for k in self._channels.keys() if k[0] == call_id]
        for key in keys:
            channel = self._channels.pop(key, None)
            if channel is not None:
                await channel.close()
        self.unregister_call_sink(call_id)


tts_dispatcher = CallTTSDispatcher()
