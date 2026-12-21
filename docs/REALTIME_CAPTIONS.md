# BridgeTalk AI — Real-Time Two-Way Translated Captions & Translated Audio

BridgeTalk AI delivers real-time two-way translated captions and streaming translated voice during active LiveKit voice and video calls without sending raw audio/video directly from mobile to FastAPI or exposing any AI provider credentials to mobile clients.

---

## 1. End-to-End Architecture

1. **Consent-Gated Subscription**: Both participants default to `speech_processing_consent = false` and `voice_translation_consent = false` on every call. Granting consent via `PATCH /api/v1/calls/{call_id}/captions/config` activates backend audio subscription and/or streaming voice synthesis.
2. **Backend LiveKit Audio Subscriber**: [livekit_audio_worker.py](file:///c:/Users/HP/Desktop/bridgetalk/backend/app/services/livekit_audio_worker.py) joins the active LiveKit room as `bt-caption-worker-<call_id>`, subscribes strictly to consenting human participants' microphone tracks via `livekit.rtc.AudioStream.from_track(track, sample_rate=16000, num_channels=1)`, and streams PCM16 frames to the backend ASR session.
3. **Partial & Finalized ASR + Translation**:
   - **Partial transcripts (`is_final=false`)** are pushed immediately over the JWT-authenticated WebSocket (`/api/v1/calls/ws`) as `caption.partial` events.
   - **Finalized transcripts (`is_final=true`)** emit `caption.translating`, translate via `SarvamTranslationProvider` or `GoogleTranslationProvider`, measure `translation_latency_ms`, persist to `call_transcript_entries` (`is_simulated=false`), and deliver `caption.final` to both participants.
4. **Separate Translated Audio Channels & Streaming TTS**:
   - When the recipient has `voice_translation_consent = true` and `translated_audio_enabled = true` (controllable independently of `captions_enabled`), [tts_dispatcher.py](file:///c:/Users/HP/Desktop/bridgetalk/backend/app/services/tts_dispatcher.py) streams finalized translated text through `SarvamStreamingTTSProvider` (`wss://api.sarvam.ai/text-to-speech/ws`, `bulbul:v4-flash`, `linear16` 16kHz PCM).
   - Synthesized PCM frames are published onto dedicated per-recipient LiveKit audio tracks:
     - `translated-audio-for-<caller_id>`
     - `translated-audio-for-<callee_id>`
   - Mobile [useTranslatedAudioTrack.ts](file:///c:/Users/HP/Desktop/bridgetalk/mobile/src/hooks/useTranslatedAudioTrack.ts) subscribes ONLY to `translated-audio-for-<currentUserId>` (never the peer's track) and mixes `original` / `translated` / `both` (ducked to 35% original volume while TTS plays) with per-track `translated_audio_volume` (`0.0`–`1.5`).
5. **Non-Cloning Voice Policy & Feedback-Loop Prevention**:
   - `SARVAM_STUDIO_VOICES` uses standard, non-cloned studio voices so synthesized translated speech remains clearly distinguishable from the original speaker's voice.
   - `is_synthesized_track_or_worker()` ensures the backend ASR worker never subscribes to `bt-caption-worker-*` or `translated-audio-for-*` tracks, and Android WebRTC AEC (`VOICE_COMMUNICATION`) suppresses acoustic echo.
6. **Synchronization, Corrections, Interruptions & Latency**:
   - Every segment shares `utterance_id` across `caption.final`, `tts.synthesizing`, `tts.playing`, `tts.completed`, `tts.cancelled`, and `tts.error` events.
   - Corrected source segments (`supersedes_utterance_id`) or overlapping speech beyond the bounded queue (`MAX_QUEUED_SEGMENTS_PER_RECIPIENT = 2`) cancel outdated synthesis immediately (`tts.cancelled`).
   - `translation_latency_ms` and `tts_first_byte_latency_ms` are measured per segment, persisted in PostgreSQL, and surfaced in the mobile UI.

---

## 2. Supported Providers, Languages & Limitations

All keys (`SARVAM_API_KEY`, `DEEPGRAM_API_KEY`, `GOOGLE_TRANSLATE_API_KEY`) live **only** in `backend/.env`.

| Provider | Role | Model | Supported BridgeTalk Languages | Known Limitations |
| --- | --- | --- | --- | --- |
| **Sarvam AI** (`sarvam`) | Streaming ASR | `saaras:v4` | `en` (`en-IN`), `ta` (`ta-IN`), `hi` (`hi-IN`), `te` (`te-IN`), `ml` (`ml-IN`), `kn` (`kn-IN`) | Requires `16000Hz` mono PCM16 (`pcm_s16le`); optimized for Indian English and Indic scripts; English accent tuning leans toward `en-IN`. |
| **Sarvam AI** (`sarvam`) | Translation | `mayura:v1` | `en`, `ta`, `hi`, `te`, `ml`, `kn` | Translates finalized segments only (not partials) to avoid unstable flicker and excess API cost. |
| **Deepgram** (`deepgram`) | Streaming ASR (Alternative) | `nova-3` | `en`, `hi`, `ta`, `te`, `kn`, `ml` | `ml` (Malayalam) support on Nova-3 is monolingual-only with more limited code-switching compared to `en`/`hi`/`ta`/`te`/`kn`. Requires a separate translation provider (`google` or `sarvam`). |
| **Google Cloud Translate** (`google`) | Translation (Alternative) | Cloud Translation v2 | `en`, `ta`, `hi`, `te`, `ml`, `kn` | Requires `GOOGLE_TRANSLATE_API_KEY` with Cloud Translation API enabled and billing active. |

---

## 3. Environment Configuration (`backend/.env`)

```env
ASR_PROVIDER=sarvam
TRANSLATION_PROVIDER=sarvam

SARVAM_API_KEY=your_sarvam_subscription_key
SARVAM_STT_WS_URL=wss://api.sarvam.ai/speech-to-text-realtime/ws
SARVAM_STT_MODEL=saaras:v4
SARVAM_TRANSLATE_URL=https://api.sarvam.ai/translate
SARVAM_TRANSLATE_MODEL=mayura:v1
```
