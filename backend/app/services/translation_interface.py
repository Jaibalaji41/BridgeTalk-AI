"""
Modular real-time media and speech-translation service interfaces.

IMPORTANT: These interfaces establish clean extension boundaries for future
production providers (e.g., LiveKit/WebRTC SFU, Whisper/Deepgram ASR,
IndicTrans2/NLLB MT, and neural TTS). No fake live network or ML inference
is simulated here; stub implementations explicitly report PENDING_INTEGRATION.
"""

from dataclasses import dataclass
from typing import Protocol

from app.services.caption_providers import (
    get_caption_provider_status,
    is_asr_configured,
    is_translation_configured,
    is_tts_configured,
)
from app.services.livekit_service import is_livekit_configured


@dataclass(frozen=True)
class IntegrationCapability:
    name: str
    status: str  # READY | PENDING_INTEGRATION
    provider: str
    notes: str


class SpeechToTextProvider(Protocol):
    """Streaming ASR interface for converting caller audio frames into text."""

    def transcribe_chunk(self, audio_bytes: bytes, source_language: str) -> dict: ...


class TranslationProvider(Protocol):
    """Low-latency text translation interface between supported languages."""

    def translate_text(
        self, text: str, source_language: str, target_language: str
    ) -> dict: ...


class TextToSpeechProvider(Protocol):
    """Neural voice synthesis interface for translated speech output."""

    def synthesize_speech(
        self, text: str, target_language: str, voice_profile: str
    ) -> dict: ...


class RealtimeSignalingProvider(Protocol):
    """WebRTC / SFU room signaling interface for voice and video calls."""

    def create_room_session(self, call_id: str, call_type: str) -> dict: ...


class PendingSpeechToTextProvider:
    def transcribe_chunk(self, audio_bytes: bytes, source_language: str) -> dict:
        return {
            "status": "PENDING_INTEGRATION",
            "source_language": source_language,
            "transcript": None,
            "message": "Streaming ASR provider is not yet connected.",
        }


class PendingTranslationProvider:
    def translate_text(
        self, text: str, source_language: str, target_language: str
    ) -> dict:
        return {
            "status": "PENDING_INTEGRATION",
            "source_language": source_language,
            "target_language": target_language,
            "translated_text": None,
            "message": "Real-time translation provider is not yet connected.",
        }


class PendingTextToSpeechProvider:
    def synthesize_speech(
        self, text: str, target_language: str, voice_profile: str = "neutral"
    ) -> dict:
        return {
            "status": "PENDING_INTEGRATION",
            "target_language": target_language,
            "voice_profile": voice_profile,
            "audio_payload": None,
            "message": "Translated voice synthesis provider is not yet connected.",
        }


class PendingRealtimeSignalingProvider:
    def create_room_session(self, call_id: str, call_type: str) -> dict:
        return {
            "status": "PENDING_INTEGRATION",
            "call_id": call_id,
            "call_type": call_type,
            "ice_servers": [],
            "room_token": None,
            "message": "WebRTC / SFU signaling is pending integration.",
        }


def get_system_capabilities() -> list[IntegrationCapability]:
    """Report ready foundation subsystems vs pending real-time integrations."""
    caption_status = get_caption_provider_status()
    return [
        IntegrationCapability(
            name="Authentication & RBAC",
            status="READY",
            provider="BridgeTalk JWT + bcrypt",
            notes="Registration, login, refresh, logout revocation, and role/ownership checks active.",
        ),
        IntegrationCapability(
            name="User Profiles & Language Preferences",
            status="READY",
            provider="PostgreSQL + SQLAlchemy",
            notes="Supports English, Tamil, Hindi, Telugu, Malayalam, and Kannada preferences.",
        ),
        IntegrationCapability(
            name="Contacts & Call History Persistence",
            status="READY",
            provider="PostgreSQL + SQLAlchemy",
            notes="Owner-scoped contacts, call session metadata, and transcript logs persisted.",
        ),
        IntegrationCapability(
            name="LiveKit Real-Time Voice & Video",
            status="READY" if is_livekit_configured() else "PENDING_INTEGRATION",
            provider="LiveKit Server / Cloud + Backend Token Minting",
            notes=(
                "LiveKit 1-to-1 room tokens and WebSocket/Expo Push signaling active."
                if is_livekit_configured()
                else "Set LIVEKIT_URL, LIVEKIT_API_KEY, and LIVEKIT_API_SECRET in backend .env."
            ),
        ),
        IntegrationCapability(
            name="Streaming Speech-to-Text (ASR)",
            status="READY" if is_asr_configured() else "PENDING_INTEGRATION",
            provider=caption_status["asr_provider"],
            notes=(
                f"Active for {', '.join(caption_status['supported_languages'])}. {caption_status['provider_notes']}"
                if is_asr_configured()
                else "Set SARVAM_API_KEY or DEEPGRAM_API_KEY on backend to enable streaming ASR."
            ),
        ),
        IntegrationCapability(
            name="Neural Machine Translation (MT)",
            status="READY" if is_translation_configured() else "PENDING_INTEGRATION",
            provider=caption_status["translation_provider"],
            notes=(
                "Translates finalized speech segments between participant caption languages."
                if is_translation_configured()
                else "Set SARVAM_API_KEY or GOOGLE_TRANSLATE_API_KEY on backend for live translation."
            ),
        ),
        IntegrationCapability(
            name="Translated Voice Synthesis (TTS)",
            status="READY" if is_tts_configured() else "PENDING_INTEGRATION",
            provider=caption_status["tts_provider"],
            notes=(
                "Streaming synthesized voice published to per-recipient LiveKit tracks using distinct studio voices."
                if is_tts_configured()
                else "Set SARVAM_API_KEY on backend to enable streaming translated voice synthesis."
            ),
        ),
    ]
