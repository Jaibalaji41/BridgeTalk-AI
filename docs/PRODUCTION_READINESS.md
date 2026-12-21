# BridgeTalk AI — Production Readiness & Security Assessment

## 1. Security & Privacy Controls Implemented

| Control | Implementation | Status |
| --- | --- | --- |
| Password Hashing | `bcrypt` (`rounds=12`) via [security.py](file:///c:/Users/HP/Desktop/bridgetalk/backend/app/core/security.py) | Implemented & Tested |
| JWT Access & Refresh Rotation | Short-lived access (`60m`), refresh (`7d`) rotated and revoked in `revoked_tokens` on `/auth/refresh` and `/auth/logout` | Implemented & Tested |
| Authenticated WebSockets | `/api/v1/calls/ws` validates JWT signature, `type == "access"`, `RevokedToken`, and `User.is_active` | Implemented & Tested |
| LiveKit Token Security | Minted only on FastAPI using backend `LIVEKIT_API_SECRET`, 15-minute TTL, restricted strictly to `caller_id` or `callee_id` on non-terminal calls | Implemented & Tested |
| API Rate Limiting | Sliding-window `RateLimitMiddleware` (`20/min` on `/api/v1/auth/*`, `120/min` on `/api/v1/*`) returning `429` + `Retry-After` | Implemented & Tested |
| Input Validation | Strict Pydantic v2 schemas (`EmailStr`, regex usernames, bounded lengths/ranges) | Implemented & Tested |
| Block & Report Safety | `POST /api/v1/users/block/{id}`, `/unblock/{id}`, `/report` (`user_reports` table); blocked callers receive `403 Forbidden` | Implemented & Tested |
| Speech & Voice Consent | Per-call opt-in `speech_processing_consent` and `voice_translation_consent` both default to `false` | Implemented & Tested |
| Non-Cloning Voice Guarantee | `SARVAM_STUDIO_VOICES` uses standard non-cloned studio voices; never clones speaker voice | Implemented & Verified |
| No Call Recording by Default | No audio/video files are recorded to disk or object storage; audio frames stream transiently only when consented | Verified in Code |

> [!IMPORTANT]
> **Encryption Disclosure**: LiveKit WebRTC media uses DTLS-SRTP transport encryption and signaling uses TLS/WSS. However, when participants explicitly opt into AI live captions or translated voice synthesis, the backend translation worker (`bt-caption-worker-<call_id>`) decrypts and forwards audio frames to the configured ASR provider. Therefore, **end-to-end encryption (E2EE) is NOT active when backend AI speech processing is enabled**.

---

## 2. Production Deployment Recommendations

1. **HTTPS / WSS Everywhere**: Deploy FastAPI behind TLS (e.g., Nginx, Caddy, Cloudflare, or AWS ALB) so `EXPO_PUBLIC_API_URL` uses `https://` and `EXPO_PUBLIC_WS_URL` uses `wss://`.
2. **Distributed Rate Limiting & Multi-Worker Signaling**: The current `InMemoryRateLimiter` and `CallSignalingManager` run in-process (`uvicorn --workers 1`). Before scaling horizontally across multiple Uvicorn workers or containers, back both with **Redis** (`redis.asyncio` pub/sub + sliding window).
3. **Managed PostgreSQL & Secrets**: Run `alembic upgrade head` in CI/CD against managed PostgreSQL (RDS / Supabase / Cloud SQL) and inject `SECRET_KEY`, `LIVEKIT_API_SECRET`, and `SARVAM_API_KEY` via a secrets manager.
4. **LiveKit TURN / Cloud**: Use LiveKit Cloud or configure TURN TLS (`443`) on self-hosted LiveKit for reliable NAT traversal across mobile carrier networks.
5. **Pre-Release Gate**: Physical two-Android-device verification (`docs/ANDROID_SETUP_GUIDE.md`) and live provider latency/accuracy measurements (`SARVAM_API_KEY` + `LIVEKIT_*`) MUST be completed before public release.
