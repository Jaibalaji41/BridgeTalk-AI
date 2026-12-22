"""
LiveKit Room Audio Subscriber & Translated Audio Publisher Worker.

- Joins an active 1-to-1 LiveKit room when speech-processing or translated-audio
  consent is granted.
- Subscribes strictly to consenting human participants' microphone tracks
  (never subscribing to its own worker identity or `translated-audio-for-*` tracks,
  preventing synthesized speech feedback loops).
- Publishes two distinct per-recipient translated audio channels:
    * `translated-audio-for-<caller_id>`
    * `translated-audio-for-<callee_id>`
"""

import asyncio
from datetime import timedelta
import logging
import uuid

from livekit import rtc
from livekit.api import AccessToken, VideoGrants
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.call import CallSession
from app.services.caption_pipeline import caption_pipeline
from app.services.caption_providers import (
    ProviderConfigurationError,
    StreamingASRSession,
    create_asr_session,
)
from app.services.livekit_service import is_livekit_configured
from app.services.signaling_manager import signaling_manager
from app.services.tts_dispatcher import (
    FRAME_CHANNELS,
    FRAME_SAMPLES_20MS,
    FRAME_SAMPLE_RATE,
    tts_dispatcher,
)

logger = logging.getLogger(__name__)

TRANSLATED_TRACK_PREFIX = "translated-audio-for-"
WORKER_IDENTITY_PREFIX = "bt-caption-worker-"


def is_synthesized_track_or_worker(identity: str, track_name: str = "") -> bool:
    """Guard against feeding synthesized TTS tracks back into ASR."""
    return identity.startswith(WORKER_IDENTITY_PREFIX) or track_name.startswith(
        TRANSLATED_TRACK_PREFIX
    )


class CallCaptionWorker:
    """Per-call LiveKit room subscriber & translated audio publisher."""

    def __init__(
        self, call_id: uuid.UUID, room_name: str, session_factory=SessionLocal
    ) -> None:
        self.call_id = call_id
        self.room_name = room_name
        self._session_factory = session_factory
        self._room: rtc.Room | None = None
        self._task: asyncio.Task | None = None
        self._participant_tasks: dict[uuid.UUID, asyncio.Task] = {}
        self._participant_tracks: dict[uuid.UUID, rtc.Track] = {}
        self._asr_sessions: dict[uuid.UUID, StreamingASRSession] = {}
        self._participant_languages: dict[uuid.UUID, str] = {}
        self._tts_sources: dict[uuid.UUID, rtc.AudioSource] = {}
        self._sync_lock = asyncio.Lock()
        self._stopped = False

    def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._stopped = False
        tts_dispatcher.register_call_sink(
            self.call_id, self._push_translated_pcm16_frame
        )
        try:
            loop = asyncio.get_running_loop()
            self._task = loop.create_task(self._run_with_reconnect())
        except RuntimeError:
            pass

    async def stop(self) -> None:
        self._stopped = True
        await tts_dispatcher.stop_call(self.call_id)
        for speaker_id in list(self._participant_tasks.keys()):
            await self._stop_speaker_stream(speaker_id)
        for source in list(self._tts_sources.values()):
            try:
                await source.aclose()
            except Exception:
                pass
        self._tts_sources.clear()
        if self._room is not None:
            try:
                await self._room.disconnect()
            except Exception:
                pass
            self._room = None
        if self._task and not self._task.done():
            self._task.cancel()

    def _load_participant_preferences_sync(
        self,
    ) -> tuple[bool, list[tuple[uuid.UUID, bool, str]]]:
        """Load active call and participant caption/audio settings synchronously."""
        db = self._session_factory()
        try:
            call = db.get(CallSession, self.call_id)
            if call is None or call.status != "active":
                return False, []
            caller_state, callee_state = caption_pipeline.get_or_init_participant_states(
                db, call
            )
            states = [caller_state, callee_state]
            any_active = any(
                s.speech_processing_consent
                or (s.voice_translation_consent and s.translated_audio_enabled)
                for s in states
            )
            if not any_active:
                return False, []
            return True, [
                (
                    st.user_id,
                    bool(st.speech_processing_consent),
                    st.spoken_language_code,
                )
                for st in states
            ]
        finally:
            db.close()

    def _load_call_participant_ids_sync(
        self,
    ) -> tuple[uuid.UUID, uuid.UUID] | None:
        """Load caller and callee IDs synchronously without touching the event loop."""
        db = self._session_factory()
        try:
            call = db.get(CallSession, self.call_id)
            if call is None:
                return None
            return (call.caller_id, call.callee_id)
        finally:
            db.close()

    async def sync_participant_preferences(self) -> None:
        """Apply consent or spoken language changes mid-call without dropping LiveKit."""
        should_stop = False
        async with self._sync_lock:
            if self._stopped:
                return
            is_active, state_rows = await asyncio.to_thread(
                self._load_participant_preferences_sync
            )
            if not is_active:
                should_stop = True
            else:
                for uid, speech_consent, spoken_lang in state_rows:
                    if not speech_consent:
                        await self._stop_speaker_stream(uid)
                        continue

                    prev_lang = self._participant_languages.get(uid)
                    if uid in self._participant_tasks and prev_lang != spoken_lang:
                        await self._stop_speaker_stream(uid)
                        track = self._participant_tracks.get(uid)
                        if track is not None:
                            await self._start_speaker_stream(uid, track, spoken_lang)
                    elif uid not in self._participant_tasks:
                        track = self._participant_tracks.get(uid)
                        if track is not None:
                            await self._start_speaker_stream(uid, track, spoken_lang)

        if should_stop:
            await self.stop()

    def _mint_worker_token(self) -> str:
        settings = get_settings()
        grants = VideoGrants(
            room_join=True,
            room=self.room_name,
            can_publish=True,
            can_subscribe=True,
            hidden=True,
        )
        return (
            AccessToken(
                api_key=settings.LIVEKIT_API_KEY,
                api_secret=settings.LIVEKIT_API_SECRET,
            )
            .with_identity(f"{WORKER_IDENTITY_PREFIX}{self.call_id}")
            .with_name("BridgeTalk Translation Worker")
            .with_ttl(timedelta(seconds=settings.LIVEKIT_TOKEN_TTL_SECONDS))
            .with_grants(grants)
            .to_jwt()
        )

    async def _ensure_translated_audio_tracks(self, room: rtc.Room) -> None:
        participant_ids = await asyncio.to_thread(self._load_call_participant_ids_sync)
        if participant_ids is None:
            return

        for recipient_id in participant_ids:
            if recipient_id in self._tts_sources:
                continue
            source = rtc.AudioSource(
                sample_rate=FRAME_SAMPLE_RATE, num_channels=FRAME_CHANNELS
            )
            track_name = f"{TRANSLATED_TRACK_PREFIX}{recipient_id}"
            track = rtc.LocalAudioTrack.create_audio_track(track_name, source)
            options = rtc.TrackPublishOptions()
            options.source = rtc.TrackSource.SOURCE_MICROPHONE
            await room.local_participant.publish_track(track, options)
            self._tts_sources[recipient_id] = source

    async def _push_translated_pcm16_frame(
        self, recipient_id: uuid.UUID, pcm_bytes: bytes, cancel_event: asyncio.Event
    ) -> None:
        if self._stopped or cancel_event.is_set():
            return
        source = self._tts_sources.get(recipient_id)
        if source is None:
            return
        frame = rtc.AudioFrame(
            data=pcm_bytes,
            sample_rate=FRAME_SAMPLE_RATE,
            num_channels=FRAME_CHANNELS,
            samples_per_channel=FRAME_SAMPLES_20MS,
        )
        await source.capture_frame(frame)
        await asyncio.sleep(0.02)

    async def _run_with_reconnect(self) -> None:
        settings = get_settings()
        attempt = 0
        while not self._stopped:
            room = rtc.Room()
            self._room = room
            disconnected_event = asyncio.Event()

            @room.on("track_subscribed")
            def on_track_subscribed(
                track: rtc.Track,
                publication: rtc.RemoteTrackPublication,
                participant: rtc.RemoteParticipant,
            ) -> None:
                if track.kind != rtc.TrackKind.KIND_AUDIO:
                    return
                if is_synthesized_track_or_worker(
                    participant.identity, publication.name or ""
                ):
                    return
                try:
                    speaker_id = uuid.UUID(participant.identity)
                except ValueError:
                    return
                self._participant_tracks[speaker_id] = track
                asyncio.create_task(self.sync_participant_preferences())

            @room.on("track_unsubscribed")
            def on_track_unsubscribed(
                track: rtc.Track,
                publication: rtc.RemoteTrackPublication,
                participant: rtc.RemoteParticipant,
            ) -> None:
                if track.kind != rtc.TrackKind.KIND_AUDIO:
                    return
                if is_synthesized_track_or_worker(
                    participant.identity, publication.name or ""
                ):
                    return
                try:
                    speaker_id = uuid.UUID(participant.identity)
                except ValueError:
                    return
                self._participant_tracks.pop(speaker_id, None)
                asyncio.create_task(self._stop_speaker_stream(speaker_id))

            @room.on("track_muted")
            def on_track_muted(
                participant: rtc.Participant,
                publication: rtc.TrackPublication,
            ) -> None:
                if publication.kind != rtc.TrackKind.KIND_AUDIO:
                    return
                if is_synthesized_track_or_worker(
                    participant.identity, publication.name or ""
                ):
                    return
                try:
                    speaker_id = uuid.UUID(participant.identity)
                except ValueError:
                    return
                asr = self._asr_sessions.get(speaker_id)
                if asr is not None:
                    asyncio.create_task(asr.flush())

            @room.on("disconnected")
            def on_disconnected(_reason=None) -> None:
                disconnected_event.set()

            try:
                token = self._mint_worker_token()
                await room.connect(settings.LIVEKIT_URL, token)
                attempt = 0
                await self._ensure_translated_audio_tracks(room)

                for participant in room.remote_participants.values():
                    if is_synthesized_track_or_worker(participant.identity):
                        continue
                    try:
                        speaker_id = uuid.UUID(participant.identity)
                    except ValueError:
                        continue
                    for pub in participant.track_publications.values():
                        if (
                            pub.track
                            and pub.track.kind == rtc.TrackKind.KIND_AUDIO
                            and not is_synthesized_track_or_worker(
                                participant.identity, pub.name or ""
                            )
                        ):
                            self._participant_tracks[speaker_id] = pub.track
                await self.sync_participant_preferences()
                await disconnected_event.wait()
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.warning("Caption/TTS worker LiveKit connection error: %s", exc)
                await self._emit_call_error(
                    f"Speech translation connection interrupted ({exc}). Reconnecting..."
                )
            finally:
                for source in list(self._tts_sources.values()):
                    try:
                        await source.aclose()
                    except Exception:
                        pass
                self._tts_sources.clear()
                try:
                    await room.disconnect()
                except Exception:
                    pass

            if self._stopped:
                break
            attempt += 1
            await asyncio.sleep(min(10, 2 ** min(attempt, 3)))

    async def _start_speaker_stream(
        self, speaker_id: uuid.UUID, track: rtc.Track, language_code: str
    ) -> None:
        if self._stopped:
            return
        await self._stop_speaker_stream(speaker_id)
        try:
            asr = create_asr_session()
        except ProviderConfigurationError as exc:
            await self._emit_call_error(str(exc))
            return

        async def _on_transcript(evt) -> None:
            await caption_pipeline.process_asr_transcript(
                call_id=self.call_id,
                speaker_id=speaker_id,
                event=evt,
                session_factory=self._session_factory,
            )

        async def _on_error(msg: str) -> None:
            await self._emit_call_error(msg)

        try:
            await asr.connect(language_code, _on_transcript, _on_error)
        except Exception as exc:
            await self._emit_call_error(f"Failed starting ASR session: {exc}")
            return

        if self._stopped:
            await asr.close()
            return

        self._asr_sessions[speaker_id] = asr
        self._participant_languages[speaker_id] = language_code
        self._participant_tasks[speaker_id] = asyncio.create_task(
            self._pump_audio_track(speaker_id, track, asr)
        )

    async def _pump_audio_track(
        self, speaker_id: uuid.UUID, track: rtc.Track, asr: StreamingASRSession
    ) -> None:
        audio_stream = rtc.AudioStream.from_track(
            track=track,
            sample_rate=FRAME_SAMPLE_RATE,
            num_channels=FRAME_CHANNELS,
        )
        try:
            async for event in audio_stream:
                if self._stopped:
                    break
                pcm_bytes = bytes(event.frame.data)
                await asr.send_audio_pcm16(pcm_bytes)
        except asyncio.CancelledError:
            await asr.flush()
        except Exception as exc:
            await self._emit_call_error(f"Audio stream interrupted: {exc}")
        finally:
            await audio_stream.aclose()
            self._participant_tasks.pop(speaker_id, None)

    async def _stop_speaker_stream(self, speaker_id: uuid.UUID) -> None:
        task = self._participant_tasks.pop(speaker_id, None)
        if task and not task.done():
            task.cancel()
        asr = self._asr_sessions.pop(speaker_id, None)
        self._participant_languages.pop(speaker_id, None)
        if asr is not None:
            await asr.flush()
            await asr.close()

    async def _emit_call_error(self, message: str) -> None:
        participants = await asyncio.to_thread(self._load_call_participant_ids_sync)
        if participants is None:
            return
        caller_id, callee_id = participants
        await signaling_manager.notify_call_participants(
            caller_id,
            callee_id,
            "caption.error",
            {"call_id": str(self.call_id), "message": message},
        )


class LiveKitCaptionWorkerManager:
    """Manages active CallCaptionWorker instances across ongoing calls."""

    def __init__(self) -> None:
        self._workers: dict[uuid.UUID, CallCaptionWorker] = {}

    async def sync_call(self, db: Session, call: CallSession) -> None:
        if call.status != "active" or not call.livekit_room_name:
            await self.stop_call(call.id)
            return

        caller_state, callee_state = caption_pipeline.get_or_init_participant_states(
            db, call
        )
        any_active = any(
            s.speech_processing_consent
            or (s.voice_translation_consent and s.translated_audio_enabled)
            for s in (caller_state, callee_state)
        )
        if not any_active:
            await self.stop_call(call.id)
            return

        if not is_livekit_configured():
            return

        worker = self._workers.get(call.id)
        if worker is None:
            bound_factory = sessionmaker(
                autocommit=False, autoflush=False, bind=db.get_bind()
            )
            worker = CallCaptionWorker(
                call.id, call.livekit_room_name, session_factory=bound_factory
            )
            self._workers[call.id] = worker
            worker.start()
        else:
            await worker.sync_participant_preferences()

    async def stop_call(self, call_id: uuid.UUID) -> None:
        worker = self._workers.pop(call_id, None)
        if worker is not None:
            await worker.stop()


caption_worker_manager = LiveKitCaptionWorkerManager()
