# BridgeTalk AI — Known Issues & Limitations

1. **Single-Worker WebSocket & Rate-Limiter State**:
   - `CallSignalingManager`, `LiveKitCaptionWorkerManager`, and `InMemoryRateLimiter` hold state in process memory. Running Uvicorn with `--workers > 1` without a Redis pub/sub adapter will isolate WebSocket connections across worker processes.
2. **Physical Android Device & Live Provider Tests Not Executed in Build Sandbox**:
   - No physical Android devices (`adb`), EAS authentication session, PostgreSQL server, LiveKit Cloud credentials, or `SARVAM_API_KEY` are available in this build environment. Live WebRTC audio/video quality, Sarvam ASR/MT/TTS accuracy, and real-network latency on Android hardware remain **unverified until tested on two physical devices**.
3. **Provider Language Caveats**:
   - **Sarvam AI** (`saaras:v4`, `mayura:v1`, `bulbul:v4-flash`) supports all 6 initial languages (`en-IN`, `ta-IN`, `hi-IN`, `te-IN`, `ml-IN`, `kn-IN`), with English tuned primarily for `en-IN`.
   - **Deepgram Nova-3** (optional alternative ASR) supports `en`, `hi`, `ta`, `te`, `kn`, while `ml` (Malayalam) is monolingual-only with more limited code-switching and requires an external translation provider (`google` or `sarvam`).
4. **Android Push Notifications Require EAS Project ID & Dev Build**:
   - Expo Push token registration on Android requires a real device (`Device.isDevice === true`), `EXPO_PUBLIC_EAS_PROJECT_ID` configured, and FCM credentials configured in EAS for background/terminated delivery.
5. **No Automated ESLint Script Configured**:
   - `mobile/package.json` includes `npm run typecheck` (`tsc --noEmit`) and Expo Metro bundle export, but ESLint is not configured yet.
6. **True E2EE Incompatible with Server-Side AI Translation**:
   - Audio is transport-encrypted (DTLS-SRTP), not end-to-end encrypted, whenever participants grant consent for server-side ASR/MT/TTS processing.
