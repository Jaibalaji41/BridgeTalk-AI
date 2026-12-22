"""
Modular Streaming Speech Recognition (ASR) and Machine Translation Providers.

All provider credentials remain strictly on the FastAPI backend.
Supported BridgeTalk language codes: en, ta, hi, te, ml, kn.
"""

from abc import ABC, abstractmethod
import asyncio
import base64
from dataclasses import dataclass
import json
import logging
import socket
import ssl
import time
from typing import AsyncIterator, Awaitable, Callable
from urllib.parse import urlencode, urlparse
import uuid

import httpx
import websockets

from app.core.config import get_settings, is_configured_value

logger = logging.getLogger(__name__)

# BCP-47 mapping used by Indian-language-capable streaming ASR & MT providers
BCP47_LOCALE_MAP: dict[str, str] = {
    "en": "en-IN",
    "ta": "ta-IN",
    "hi": "hi-IN",
    "te": "te-IN",
    "ml": "ml-IN",
    "kn": "kn-IN",
}

PROVIDER_CAPABILITIES = {
    "sarvam": {
        "display_name": "Sarvam AI (saaras:v4 + mayura:v1 + bulbul:v4-flash)",
        "asr_languages": ["en", "ta", "hi", "te", "ml", "kn"],
        "translation_languages": ["en", "ta", "hi", "te", "ml", "kn"],
        "tts_languages": ["en", "ta", "hi", "te", "ml", "kn"],
        "limitations": (
            "Expects 16kHz mono PCM16 audio; streaming TTS uses distinct non-cloned studio voices."
        ),
    },
    "deepgram": {
        "display_name": "Deepgram Streaming STT (nova-3)",
        "asr_languages": ["en", "hi", "ta", "te", "kn", "ml"],
        "translation_languages": [],
        "limitations": (
            "Nova-3 supports en, hi, ta, te, kn in streaming; Malayalam (ml) support is "
            "monolingual-only with limited code-switching. Requires a separate translation provider."
        ),
    },
    "google": {
        "display_name": "Google Cloud Translation v2",
        "asr_languages": [],
        "translation_languages": ["en", "ta", "hi", "te", "ml", "kn"],
        "limitations": "Requires GOOGLE_TRANSLATE_API_KEY with Cloud Translation API enabled.",
    },
}


class ProviderConfigurationError(RuntimeError):
    """Raised when an ASR or translation provider credential is missing or unsupported."""


class TranslationExecutionError(RuntimeError):
    """Raised when a translation provider request fails."""


@dataclass(frozen=True)
class ASRTranscriptEvent:
    utterance_id: str
    sequence_number: int
    text: str
    language_code: str
    is_final: bool
    speech_final: bool
    provider_name: str
    supersedes_utterance_id: str | None = None


TranscriptCallback = Callable[[ASRTranscriptEvent], Awaitable[None]]
ErrorCallback = Callable[[str], Awaitable[None]]


class StreamingASRSession(ABC):
    """Modular interface for streaming audio frames into partial & final transcripts."""

    provider_id: str

    @abstractmethod
    async def connect(
        self,
        language_code: str,
        on_transcript: TranscriptCallback,
        on_error: ErrorCallback,
    ) -> None: ...

    @abstractmethod
    async def send_audio_pcm16(self, pcm_bytes: bytes) -> None: ...

    @abstractmethod
    async def flush(self) -> None: ...

    @abstractmethod
    async def close(self) -> None: ...


class TextTranslationProvider(ABC):
    """Modular interface for translating finalized transcripts."""

    provider_id: str

    @abstractmethod
    async def translate(
        self,
        text: str,
        source_language: str,
        target_language: str,
    ) -> str: ...


class TTSExecutionError(RuntimeError):
    """Raised when a streaming TTS provider fails."""


class StreamingTTSProvider(ABC):
    """Modular interface for streaming translated text into 16kHz mono PCM16 audio."""

    provider_id: str

    @abstractmethod
    def synthesize_stream(
        self,
        text: str,
        language_code: str,
        voice_gender: str = "neutral",
        cancel_event: asyncio.Event | None = None,
    ) -> AsyncIterator[bytes]: ...


async def _diagnose_ws_connect_failure(
    ws_url: str, exc: Exception, elapsed_s: float
) -> str:
    """Safely classify WebSocket opening failures into DNS / TCP / TLS / WS stages."""
    parsed = urlparse(ws_url)
    host = parsed.hostname or ""
    port = parsed.port or (443 if parsed.scheme == "wss" else 80)
    use_tls = parsed.scheme == "wss"
    loop = asyncio.get_running_loop()

    try:
        infos = await asyncio.wait_for(
            loop.getaddrinfo(
                host, port, family=socket.AF_INET, type=socket.SOCK_STREAM
            ),
            timeout=3.0,
        )
        ip = infos[0][4][0] if infos else host
    except Exception as dns_exc:
        return f"[DNS] failed resolving {host} via IPv4 after {elapsed_s:.1f}s ({dns_exc})"

    writer = None
    try:
        _, writer = await asyncio.wait_for(
            asyncio.open_connection(ip, port), timeout=3.0
        )
    except Exception as tcp_exc:
        return (
            f"[TCP] cannot reach {host} ({ip}:{port}) after {elapsed_s:.1f}s "
            f"({type(tcp_exc).__name__}: {tcp_exc})"
        )
    finally:
        if writer is not None:
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass

    if use_tls:
        tls_writer = None
        try:
            ctx = ssl.create_default_context()
            _, tls_writer = await asyncio.wait_for(
                asyncio.open_connection(
                    ip, port, ssl=ctx, server_hostname=host
                ),
                timeout=4.0,
            )
        except Exception as tls_exc:
            return (
                f"[TLS] handshake failed with {host} ({ip}:{port}) after {elapsed_s:.1f}s "
                f"({type(tls_exc).__name__}: {tls_exc})"
            )
        finally:
            if tls_writer is not None:
                tls_writer.close()
                try:
                    await tls_writer.wait_closed()
                except Exception:
                    pass

    return (
        f"[WebSocket] upgrade failed for {host} ({ip}:{port}) after {elapsed_s:.1f}s "
        f"({type(exc).__name__}: {exc})"
    )


class SarvamStreamingASRSession(StreamingASRSession):
    """Real-time streaming ASR session backed by Sarvam AI WebSocket API."""

    provider_id = "sarvam:saaras:v4"

    def __init__(
        self,
        api_key: str,
        ws_url: str,
        model: str = "saaras:v4",
        connect_max_attempts: int = 3,
        retry_backoff_base: float = 0.5,
    ) -> None:
        self._api_key = api_key
        self._ws_url = ws_url
        self._model = model
        self._connect_max_attempts = max(1, connect_max_attempts)
        self._retry_backoff_base = max(0.0, retry_backoff_base)
        self._ws = None
        self._recv_task: asyncio.Task | None = None
        self._closed = False
        self._language_code = "en"
        self._on_transcript: TranscriptCallback | None = None
        self._on_error: ErrorCallback | None = None
        self._turn_index = 1
        self._seq = 0
        self._session_uid = uuid.uuid4().hex[:8]
        self._socket_generation = 0
        self._current_utterance_id = f"sarvam-{self._session_uid}-t1"
        self._connect_lock = asyncio.Lock()
        self._reconnect_lock = asyncio.Lock()

    async def connect(
        self,
        language_code: str,
        on_transcript: TranscriptCallback,
        on_error: ErrorCallback,
    ) -> None:
        self._language_code = language_code.lower()
        self._on_transcript = on_transcript
        self._on_error = on_error
        self._closed = False
        async with self._connect_lock:
            await self._connect_with_retry()

    async def _connect_with_retry(self) -> None:
        last_exc: Exception | None = None
        for attempt in range(1, self._connect_max_attempts + 1):
            if self._closed:
                return
            try:
                await self._open_socket()
                return
            except ProviderConfigurationError:
                raise
            except Exception as exc:
                last_exc = exc
                if self._closed or attempt >= self._connect_max_attempts:
                    raise
                delay = min(4.0, self._retry_backoff_base * (2 ** (attempt - 1)))
                await asyncio.sleep(delay)
        if last_exc is not None:
            raise last_exc

    async def _open_socket(self) -> None:
        locale = BCP47_LOCALE_MAP.get(self._language_code)
        if not locale:
            raise ProviderConfigurationError(
                f"Language '{self._language_code}' is not supported by Sarvam ASR."
            )

        await self._close_active_socket()
        params = urlencode(
            {
                "model": self._model,
                "language_code": locale,
                "encoding": "linear16",
                "sample_rate": "16000",
            }
        )
        url = f"{self._ws_url}?{params}"
        headers = {"Api-Subscription-Key": self._api_key}
        timeout = max(25.0, float(get_settings().PROVIDER_TIMEOUT_SECONDS))
        t0 = time.monotonic()
        try:
            ws = await websockets.connect(
                url,
                additional_headers=headers,
                open_timeout=timeout,
                family=socket.AF_INET,
            )
        except TimeoutError as exc:
            diag = await _diagnose_ws_connect_failure(
                self._ws_url, exc, time.monotonic() - t0
            )
            raise TimeoutError(diag) from exc
        except Exception as exc:
            diag = await _diagnose_ws_connect_failure(
                self._ws_url, exc, time.monotonic() - t0
            )
            raise type(exc)(diag) if isinstance(exc, OSError) else RuntimeError(diag) from exc
        if self._closed:
            try:
                await ws.close()
            except Exception:
                pass
            return
        self._ws = ws
        self._socket_generation += 1
        generation = self._socket_generation
        self._recv_task = asyncio.create_task(self._listen_loop(ws, generation))

    async def _close_active_socket(self) -> None:
        old_task = self._recv_task
        self._recv_task = None
        if old_task is not None and not old_task.done() and old_task is not asyncio.current_task():
            old_task.cancel()
        old_ws = self._ws
        self._ws = None
        if old_ws is not None:
            try:
                await old_ws.close()
            except Exception:
                pass

    async def _listen_loop(self, ws, socket_generation: int) -> None:
        try:
            async for raw_msg in ws:
                if self._closed or self._ws is not ws:
                    break
                try:
                    payload = json.loads(raw_msg)
                except json.JSONDecodeError:
                    continue

                event_name = (payload.get("event") or payload.get("type") or "").strip()
                data_obj = (
                    payload.get("data")
                    if isinstance(payload.get("data"), dict)
                    else payload
                )

                if event_name == "error" or payload.get("is_fatal"):
                    err_msg = (
                        payload.get("message")
                        or payload.get("detail")
                        or data_obj.get("message")
                        or str(payload)
                    )
                    if self._on_error:
                        await self._on_error(f"Sarvam ASR error: {err_msg}")
                    if payload.get("is_fatal"):
                        break
                    continue

                if event_name in {
                    "session.begin",
                    "session.end",
                    "vad.speech_start",
                    "vad.speech_end",
                }:
                    continue

                transcript = (
                    payload.get("text") or data_obj.get("transcript") or ""
                ).strip()
                if not transcript:
                    continue

                if event_name == "transcript.partial":
                    is_final = False
                elif event_name == "transcript.final":
                    is_final = True
                else:
                    is_final = bool(
                        data_obj.get("is_final")
                        or (
                            event_name in {"final", "data"}
                            and data_obj.get("is_final", True)
                        )
                    )

                self._seq += 1
                utterance_idx = payload.get("utterance_idx")
                if utterance_idx is not None:
                    utterance_id = (
                        f"sarvam-{self._session_uid}-g{socket_generation}-u{utterance_idx}"
                    )
                else:
                    utterance_id = (
                        data_obj.get("request_id")
                        or self._current_utterance_id
                    )

                if self._on_transcript:
                    await self._on_transcript(
                        ASRTranscriptEvent(
                            utterance_id=str(utterance_id),
                            sequence_number=self._seq,
                            text=transcript,
                            language_code=self._language_code,
                            is_final=is_final,
                            speech_final=is_final,
                            provider_name=self.provider_id,
                        )
                    )

                if is_final and utterance_idx is None:
                    self._turn_index += 1
                    self._current_utterance_id = (
                        f"sarvam-{self._session_uid}-t{self._turn_index}"
                    )
        except asyncio.CancelledError:
            return
        except Exception as exc:
            if not self._closed and self._ws is ws:
                if self._on_error:
                    await self._on_error(
                        f"Sarvam ASR stream disconnected ({exc}). Attempting reconnect..."
                    )
                await self._attempt_reconnect(ws)

    async def _attempt_reconnect(self, failed_ws) -> None:
        async with self._reconnect_lock:
            if self._closed or self._ws is not failed_ws:
                return
            for attempt in range(1, self._connect_max_attempts + 1):
                if self._closed:
                    return
                delay = min(4.0, self._retry_backoff_base * (2 ** (attempt - 1)))
                await asyncio.sleep(delay)
                if self._closed:
                    return
                try:
                    await self._open_socket()
                    return
                except Exception as exc:
                    if (
                        attempt == self._connect_max_attempts
                        and self._on_error
                        and not self._closed
                    ):
                        await self._on_error(
                            f"Sarvam ASR reconnect failed after {self._connect_max_attempts} attempts: {exc}"
                        )

    async def send_audio_pcm16(self, pcm_bytes: bytes) -> None:
        ws = self._ws
        if self._closed or ws is None or not pcm_bytes:
            return
        frame = {
            "event": "audio_input",
            "audio": base64.b64encode(pcm_bytes).decode("ascii"),
        }
        try:
            await ws.send(json.dumps(frame))
        except Exception as exc:
            if not self._closed and self._ws is ws and self._on_error:
                await self._on_error(f"Failed streaming audio to Sarvam ASR: {exc}")

    async def flush(self) -> None:
        ws = self._ws
        if self._closed or ws is None:
            return
        try:
            await ws.send(json.dumps({"event": "flush"}))
        except Exception:
            pass

    async def close(self) -> None:
        self._closed = True
        await self._close_active_socket()


class DeepgramStreamingASRSession(StreamingASRSession):
    """Real-time streaming ASR session backed by Deepgram Nova-3 WebSocket API."""

    provider_id = "deepgram:nova-3"

    def __init__(self, api_key: str, ws_url: str, model: str = "nova-3") -> None:
        self._api_key = api_key
        self._ws_url = ws_url
        self._model = model
        self._ws = None
        self._recv_task: asyncio.Task | None = None
        self._closed = False
        self._language_code = "en"
        self._on_transcript: TranscriptCallback | None = None
        self._on_error: ErrorCallback | None = None
        self._turn_index = 1
        self._seq = 0
        self._current_utterance_id = f"dg-turn-1-{uuid.uuid4().hex[:8]}"

    async def connect(
        self,
        language_code: str,
        on_transcript: TranscriptCallback,
        on_error: ErrorCallback,
    ) -> None:
        self._language_code = language_code.lower()
        self._on_transcript = on_transcript
        self._on_error = on_error
        self._closed = False

        supported = PROVIDER_CAPABILITIES["deepgram"]["asr_languages"]
        if self._language_code not in supported:
            raise ProviderConfigurationError(
                f"Language '{self._language_code}' is not supported by Deepgram Nova-3."
            )

        params = urlencode(
            {
                "model": self._model,
                "language": self._language_code,
                "encoding": "linear16",
                "sample_rate": "16000",
                "channels": "1",
                "interim_results": "true",
                "endpointing": "300",
                "smart_format": "true",
            }
        )
        url = f"{self._ws_url}?{params}"
        headers = {"Authorization": f"Token {self._api_key}"}
        timeout = get_settings().PROVIDER_TIMEOUT_SECONDS
        self._ws = await websockets.connect(
            url, additional_headers=headers, open_timeout=timeout
        )
        self._recv_task = asyncio.create_task(self._listen_loop())

    async def _listen_loop(self) -> None:
        assert self._ws is not None
        try:
            async for raw_msg in self._ws:
                if self._closed:
                    break
                try:
                    payload = json.loads(raw_msg)
                except json.JSONDecodeError:
                    continue

                if payload.get("type") == "Error":
                    if self._on_error:
                        await self._on_error(
                            f"Deepgram ASR error: {payload.get('message', payload)}"
                        )
                    continue

                channel = payload.get("channel") or {}
                alternatives = channel.get("alternatives") or []
                if not alternatives:
                    continue
                transcript = (alternatives[0].get("transcript") or "").strip()
                if not transcript:
                    continue

                is_final = bool(payload.get("is_final", False))
                speech_final = bool(payload.get("speech_final", False))
                self._seq += 1

                if self._on_transcript:
                    await self._on_transcript(
                        ASRTranscriptEvent(
                            utterance_id=self._current_utterance_id,
                            sequence_number=self._seq,
                            text=transcript,
                            language_code=self._language_code,
                            is_final=is_final or speech_final,
                            speech_final=speech_final,
                            provider_name=self.provider_id,
                        )
                    )

                if is_final or speech_final:
                    self._turn_index += 1
                    self._current_utterance_id = (
                        f"dg-turn-{self._turn_index}-{uuid.uuid4().hex[:8]}"
                    )
        except asyncio.CancelledError:
            return
        except Exception as exc:
            if not self._closed:
                if self._on_error:
                    await self._on_error(
                        f"Deepgram ASR stream disconnected ({exc}). Attempting reconnect..."
                    )
                await self._attempt_reconnect()

    async def _attempt_reconnect(self, max_attempts: int = 3) -> None:
        for attempt in range(1, max_attempts + 1):
            if self._closed:
                return
            await asyncio.sleep(min(4.0, 0.5 * (2 ** (attempt - 1))))
            if self._closed:
                return
            try:
                await self.connect(
                    self._language_code,
                    self._on_transcript,
                    self._on_error,
                )
                return
            except Exception as exc:
                if attempt == max_attempts and self._on_error and not self._closed:
                    await self._on_error(
                        f"Deepgram ASR reconnect failed after {max_attempts} attempts: {exc}"
                    )

    async def send_audio_pcm16(self, pcm_bytes: bytes) -> None:
        if self._closed or self._ws is None or not pcm_bytes:
            return
        try:
            await self._ws.send(pcm_bytes)
        except Exception as exc:
            if not self._closed and self._on_error:
                await self._on_error(f"Failed streaming audio to Deepgram: {exc}")

    async def flush(self) -> None:
        if self._closed or self._ws is None:
            return
        try:
            await self._ws.send(json.dumps({"type": "Finalize"}))
        except Exception:
            pass

    async def close(self) -> None:
        self._closed = True
        if self._recv_task and not self._recv_task.done():
            self._recv_task.cancel()
        if self._ws is not None:
            try:
                await self._ws.send(json.dumps({"type": "CloseStream"}))
            except Exception:
                pass
            try:
                await self._ws.close()
            except Exception:
                pass
            self._ws = None


class SarvamTranslationProvider(TextTranslationProvider):
    """Real machine translation provider using Sarvam AI /translate."""

    provider_id = "sarvam:mayura:v1"

    def __init__(self, api_key: str, url: str, model: str = "mayura:v1") -> None:
        self._api_key = api_key
        self._url = url
        self._model = model

    async def translate(
        self, text: str, source_language: str, target_language: str
    ) -> str:
        src = BCP47_LOCALE_MAP.get(source_language.lower())
        tgt = BCP47_LOCALE_MAP.get(target_language.lower())
        if not src or not tgt:
            raise TranslationExecutionError(
                f"Unsupported translation pair {source_language} -> {target_language}."
            )
        if src == tgt:
            return text

        payload = {
            "input": text,
            "source_language_code": src,
            "target_language_code": tgt,
            "model": self._model,
            "mode": "formal",
            "enable_preprocessing": True,
        }
        headers = {
            "Content-Type": "application/json",
            "api-subscription-key": self._api_key,
        }
        timeout = get_settings().PROVIDER_TIMEOUT_SECONDS
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(self._url, json=payload, headers=headers)
                if resp.status_code >= 400:
                    raise TranslationExecutionError(
                        f"Sarvam Translate returned HTTP {resp.status_code}: {resp.text}"
                    )
                body = resp.json()
                translated = (body.get("translated_text") or "").strip()
                if not translated:
                    raise TranslationExecutionError(
                        "Sarvam Translate returned an empty translation."
                    )
                return translated
        except httpx.TimeoutException:
            raise TranslationExecutionError(
                f"Sarvam Translate timed out after {timeout}s."
            )
        except TranslationExecutionError:
            raise
        except Exception as exc:
            raise TranslationExecutionError(f"Sarvam Translate request failed: {exc}")


class GoogleTranslationProvider(TextTranslationProvider):
    """Real machine translation provider using Google Cloud Translation v2 REST API."""

    provider_id = "google:translate-v2"

    def __init__(self, api_key: str) -> None:
        self._api_key = api_key

    async def translate(
        self, text: str, source_language: str, target_language: str
    ) -> str:
        src = source_language.lower()
        tgt = target_language.lower()
        if src == tgt:
            return text

        url = f"https://translation.googleapis.com/language/translate/v2?key={self._api_key}"
        payload = {"q": text, "source": src, "target": tgt, "format": "text"}
        timeout = get_settings().PROVIDER_TIMEOUT_SECONDS
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(url, json=payload)
                if resp.status_code >= 400:
                    raise TranslationExecutionError(
                        f"Google Translate returned HTTP {resp.status_code}: {resp.text}"
                    )
                data = resp.json()
                translations = data.get("data", {}).get("translations") or []
                if not translations:
                    raise TranslationExecutionError(
                        "Google Translate returned no translations."
                    )
                return (translations[0].get("translatedText") or "").strip()
        except httpx.TimeoutException:
            raise TranslationExecutionError(
                f"Google Translate timed out after {timeout}s."
            )
        except TranslationExecutionError:
            raise
        except Exception as exc:
            raise TranslationExecutionError(f"Google Translate request failed: {exc}")


# Distinct non-cloned studio voices verified against Sarvam bulbul:v4-flash
SARVAM_STUDIO_VOICES: dict[str, dict[str, str]] = {
    "en": {"neutral": "simran_en_customer", "female": "simran_en_customer", "male": "shubh_en_narration"},
    "hi": {"neutral": "kavya_hi_conversational", "female": "kavya_hi_conversational", "male": "shubh_hi_customer"},
    "ta": {"neutral": "nila_ta_customer", "female": "nila_ta_customer", "male": "arun_ta_customer"},
    "te": {"neutral": "kavitha_te_conversation", "female": "kavitha_te_conversation", "male": "tarun_te_narration"},
    "ml": {"neutral": "anagha_ml_companion", "female": "anagha_ml_companion", "male": "sreejith_ml_customer"},
    "kn": {"neutral": "chaitra_kn_conversation", "female": "chaitra_kn_conversation", "male": "chetan_kn_conversation"},
}


class SarvamStreamingTTSProvider(StreamingTTSProvider):
    """
    Real-time streaming text-to-speech provider backed by Sarvam AI WebSocket API.
    Streams raw 16kHz mono linear16 PCM chunks using standard non-cloned studio voices.
    """

    provider_id = "sarvam:bulbul:v4-flash"

    def __init__(
        self, api_key: str, ws_url: str, model: str = "bulbul:v4-flash"
    ) -> None:
        self._api_key = api_key
        self._ws_url = ws_url
        self._model = model

    async def synthesize_stream(
        self,
        text: str,
        language_code: str,
        voice_gender: str = "neutral",
        cancel_event: asyncio.Event | None = None,
    ) -> AsyncIterator[bytes]:
        lang = language_code.lower()
        locale = BCP47_LOCALE_MAP.get(lang)
        if not locale:
            raise TTSExecutionError(
                f"Language '{language_code}' is not supported by Sarvam TTS."
            )

        voice_map = SARVAM_STUDIO_VOICES.get(lang, SARVAM_STUDIO_VOICES["en"])
        speaker = voice_map.get(voice_gender, voice_map["neutral"])
        url = f"{self._ws_url}?{urlencode({'model': self._model, 'send_completion_event': 'true'})}"
        headers = {"Api-Subscription-Key": self._api_key}

        timeout = max(15.0, float(get_settings().PROVIDER_TIMEOUT_SECONDS))
        try:
            async with websockets.connect(
                url,
                additional_headers=headers,
                open_timeout=timeout,
                family=socket.AF_INET,
            ) as ws:
                config_msg = {
                    "type": "config",
                    "data": {
                        "language_code": locale,
                        "model": self._model,
                        "speaker": speaker,
                        "output_audio_codec": "linear16",
                        "speech_sample_rate": "16000",
                        "pace": 1.0,
                    },
                }
                await ws.send(json.dumps(config_msg))
                await ws.send(json.dumps({"type": "text", "data": {"text": text}}))
                await ws.send(json.dumps({"type": "flush"}))

                while True:
                    if cancel_event is not None and cancel_event.is_set():
                        break
                    try:
                        raw_msg = await asyncio.wait_for(ws.recv(), timeout=timeout)
                    except websockets.exceptions.ConnectionClosed:
                        break
                    except asyncio.TimeoutError:
                        raise TTSExecutionError(
                            f"Sarvam streaming TTS timed out after {timeout}s."
                        )
                    if isinstance(raw_msg, bytes):
                        if raw_msg:
                            yield raw_msg
                        continue

                    try:
                        payload = json.loads(raw_msg)
                    except json.JSONDecodeError:
                        continue

                    msg_type = payload.get("type", "")
                    if msg_type == "error":
                        err = payload.get("data", {}).get("message") or str(payload)
                        raise TTSExecutionError(f"Sarvam TTS error: {err}")
                    if msg_type in {"final", "event"} and payload.get("data", {}).get("event_type") == "final":
                        break
                    data_obj = payload.get("data") if isinstance(payload.get("data"), dict) else payload
                    b64_audio = data_obj.get("audio")
                    if b64_audio:
                        chunk = base64.b64decode(b64_audio)
                        if chunk:
                            yield chunk
        except TTSExecutionError:
            raise
        except Exception as exc:
            raise TTSExecutionError(f"Sarvam streaming TTS failed: {exc}")


def resolve_asr_provider_name() -> str:
    settings = get_settings()
    choice = settings.ASR_PROVIDER.lower().strip()
    if choice == "auto":
        if settings.SARVAM_API_KEY.strip():
            return "sarvam"
        if settings.DEEPGRAM_API_KEY.strip():
            return "deepgram"
        return "sarvam"
    return choice


def resolve_translation_provider_name() -> str:
    settings = get_settings()
    choice = settings.TRANSLATION_PROVIDER.lower().strip()
    if choice == "auto":
        if settings.SARVAM_API_KEY.strip():
            return "sarvam"
        if settings.GOOGLE_TRANSLATE_API_KEY.strip():
            return "google"
        return "sarvam"
    return choice


def is_asr_configured() -> bool:
    settings = get_settings()
    provider = resolve_asr_provider_name()
    if provider == "sarvam":
        return is_configured_value(settings.SARVAM_API_KEY)
    if provider == "deepgram":
        return is_configured_value(settings.DEEPGRAM_API_KEY)
    return False


def is_translation_configured() -> bool:
    settings = get_settings()
    provider = resolve_translation_provider_name()
    if provider == "sarvam":
        return is_configured_value(settings.SARVAM_API_KEY)
    if provider == "google":
        return is_configured_value(settings.GOOGLE_TRANSLATE_API_KEY)
    return False


def create_asr_session() -> StreamingASRSession:
    settings = get_settings()
    provider = resolve_asr_provider_name()
    if provider == "sarvam":
        if not is_configured_value(settings.SARVAM_API_KEY):
            raise ProviderConfigurationError(
                "SARVAM_API_KEY is not configured on the backend."
            )
        return SarvamStreamingASRSession(
            api_key=settings.SARVAM_API_KEY.strip(),
            ws_url=settings.SARVAM_STT_WS_URL,
            model=settings.SARVAM_STT_MODEL,
        )
    if provider == "deepgram":
        if not is_configured_value(settings.DEEPGRAM_API_KEY):
            raise ProviderConfigurationError(
                "DEEPGRAM_API_KEY is not configured on the backend."
            )
        return DeepgramStreamingASRSession(
            api_key=settings.DEEPGRAM_API_KEY.strip(),
            ws_url=settings.DEEPGRAM_STT_WS_URL,
            model=settings.DEEPGRAM_STT_MODEL,
        )
    raise ProviderConfigurationError(f"Unknown ASR provider '{provider}'.")


def create_translation_provider() -> TextTranslationProvider:
    settings = get_settings()
    provider = resolve_translation_provider_name()
    if provider == "sarvam":
        if not is_configured_value(settings.SARVAM_API_KEY):
            raise ProviderConfigurationError(
                "SARVAM_API_KEY is not configured on the backend for translation."
            )
        return SarvamTranslationProvider(
            api_key=settings.SARVAM_API_KEY.strip(),
            url=settings.SARVAM_TRANSLATE_URL,
            model=settings.SARVAM_TRANSLATE_MODEL,
        )
    if provider == "google":
        if not is_configured_value(settings.GOOGLE_TRANSLATE_API_KEY):
            raise ProviderConfigurationError(
                "GOOGLE_TRANSLATE_API_KEY is not configured on the backend."
            )
        return GoogleTranslationProvider(
            api_key=settings.GOOGLE_TRANSLATE_API_KEY.strip()
        )
    raise ProviderConfigurationError(f"Unknown translation provider '{provider}'.")


def resolve_tts_provider_name() -> str:
    settings = get_settings()
    choice = settings.TTS_PROVIDER.lower().strip()
    if choice == "auto":
        return "sarvam"
    return choice


def is_tts_configured() -> bool:
    settings = get_settings()
    provider = resolve_tts_provider_name()
    if provider == "sarvam":
        return is_configured_value(settings.SARVAM_API_KEY)
    return False


def create_tts_provider() -> StreamingTTSProvider:
    settings = get_settings()
    provider = resolve_tts_provider_name()
    if provider == "sarvam":
        if not is_configured_value(settings.SARVAM_API_KEY):
            raise ProviderConfigurationError(
                "SARVAM_API_KEY is not configured on the backend for streaming TTS."
            )
        return SarvamStreamingTTSProvider(
            api_key=settings.SARVAM_API_KEY.strip(),
            ws_url=settings.SARVAM_TTS_WS_URL,
            model=settings.SARVAM_TTS_MODEL,
        )
    raise ProviderConfigurationError(f"Unknown TTS provider '{provider}'.")


def get_caption_provider_status() -> dict:
    asr_name = resolve_asr_provider_name()
    mt_name = resolve_translation_provider_name()
    tts_name = resolve_tts_provider_name()
    asr_cap = PROVIDER_CAPABILITIES.get(asr_name, {})
    mt_cap = PROVIDER_CAPABILITIES.get(mt_name, {})
    tts_cap = PROVIDER_CAPABILITIES.get(tts_name, {})

    asr_langs = set(asr_cap.get("asr_languages", []))
    mt_langs = set(mt_cap.get("translation_languages", []))
    combined = sorted(asr_langs & mt_langs) if (asr_langs and mt_langs) else sorted(asr_langs)

    notes_parts = []
    if asr_cap.get("limitations"):
        notes_parts.append(f"ASR: {asr_cap['limitations']}")
    if mt_cap.get("limitations") and mt_name != asr_name:
        notes_parts.append(f"Translation: {mt_cap['limitations']}")

    return {
        "asr_provider": asr_cap.get("display_name", asr_name),
        "translation_provider": mt_cap.get("display_name", mt_name),
        "tts_provider": tts_cap.get("display_name", tts_name),
        "asr_ready": is_asr_configured(),
        "translation_ready": is_translation_configured(),
        "tts_ready": is_tts_configured(),
        "supported_languages": combined,
        "provider_notes": " ".join(notes_parts),
    }
