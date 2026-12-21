# BridgeTalk AI — Environment Configuration

All sensitive credentials live **exclusively** in `backend/.env` (never committed to Git and never bundled into the mobile app).

---

## 1. Backend Environment Variables (`backend/.env`)

Reference template: [backend/.env.example](file:///c:/Users/HP/Desktop/bridgetalk/backend/.env.example)

| Variable | Required | Default / Example | Purpose |
| --- | --- | --- | --- |
| `DATABASE_URL` | Yes | `postgresql+psycopg://bridgetalk:bridgetalk_dev_password@localhost:5432/bridgetalk_db` | PostgreSQL 15+ SQLAlchemy/Alembic connection string |
| `SECRET_KEY` | Yes | `change-this-to-a-long-random-secret` | JWT signing secret (`HS256`). Also syncs `JWT_SECRET_KEY` |
| `JWT_ALGORITHM` | No | `HS256` | JWT signing algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | `60` | Short-lived access token TTL |
| `REFRESH_TOKEN_EXPIRE_DAYS` | No | `7` | Refresh token TTL (rotated on refresh) |
| `RATE_LIMIT_ENABLED` | No | `true` | Enables `RateLimitMiddleware` |
| `RATE_LIMIT_AUTH_PER_MINUTE` | No | `20` | Max `/api/v1/auth/*` requests per IP per minute |
| `RATE_LIMIT_API_PER_MINUTE` | No | `120` | Max general `/api/v1/*` requests per IP per minute |
| `CORS_ORIGINS` | Yes | `["http://localhost:8081"]` | Allowed origins for dev/web clients |
| `LIVEKIT_URL` | Yes (for calls) | `wss://your-project.livekit.cloud` | LiveKit Cloud or self-hosted WebSocket URL |
| `LIVEKIT_API_KEY` | Yes (for calls) | `API...` | LiveKit API key (backend-only) |
| `LIVEKIT_API_SECRET` | Yes (for calls) | `...` | LiveKit signing secret (backend-only) |
| `LIVEKIT_TOKEN_TTL_SECONDS` | No | `900` | Short-lived 15-minute LiveKit participant token TTL |
| `CALL_RING_TIMEOUT_SECONDS` | No | `45` | Ring duration before call transitions to `missed` |
| `ASR_PROVIDER` | No | `sarvam` | `sarvam` \| `deepgram` \| `auto` |
| `TRANSLATION_PROVIDER` | No | `sarvam` | `sarvam` \| `google` \| `auto` |
| `TTS_PROVIDER` | No | `sarvam` | `sarvam` \| `auto` |
| `SARVAM_API_KEY` | Yes (for AI) | `...` | Sarvam AI subscription key (supports `en, ta, hi, te, ml, kn`) |
| `SARVAM_STT_WS_URL` | No | `wss://api.sarvam.ai/speech-to-text-realtime/ws` | Sarvam streaming ASR WebSocket |
| `SARVAM_STT_MODEL` | No | `saaras:v4` | Sarvam streaming ASR model |
| `SARVAM_TRANSLATE_URL` | No | `https://api.sarvam.ai/translate` | Sarvam translation endpoint |
| `SARVAM_TRANSLATE_MODEL` | No | `mayura:v1` | Sarvam translation model |
| `SARVAM_TTS_WS_URL` | No | `wss://api.sarvam.ai/text-to-speech/ws` | Sarvam streaming TTS WebSocket |
| `SARVAM_TTS_MODEL` | No | `bulbul:v4-flash` | Sarvam streaming TTS model |
| `DEEPGRAM_API_KEY` | Optional | `...` | Alternative streaming ASR (`nova-3`) |
| `GOOGLE_TRANSLATE_API_KEY` | Optional | `...` | Alternative translation (`Cloud Translation v2`) |
| `PROVIDER_TIMEOUT_SECONDS` | No | `8.0` | HTTP timeout for translation provider calls |
| `EXPO_PUSH_ACCESS_TOKEN` | Optional | `""` | Optional Expo Push API bearer token |

---

## 2. Mobile Environment Variables (`mobile/.env`)

Reference template: [mobile/.env.example](file:///c:/Users/HP/Desktop/bridgetalk/mobile/.env.example)

| Variable | Required | Example | Purpose |
| --- | --- | --- | --- |
| `EXPO_PUBLIC_API_URL` | Yes | `http://192.168.1.42:8000/api/v1` | FastAPI base URL reachable from physical Android devices |
| `EXPO_PUBLIC_WS_URL` | No | `ws://192.168.1.42:8000/api/v1` | Optional WebSocket override (auto-derived from `EXPO_PUBLIC_API_URL`) |
| `EXPO_PUBLIC_EAS_PROJECT_ID` | Yes (for push) | `<eas-project-uuid>` | EAS project UUID for `Notifications.getExpoPushTokenAsync` |
| `EXPO_PUBLIC_APP_ENV` | No | `development` | Environment label |
| `EXPO_PUBLIC_ENABLE_DEMO_PREVIEW` | No | `false` | Leave unset/`false` in production; only for dev preview |

> **Security Rule**: Never place `SECRET_KEY`, `LIVEKIT_API_SECRET`, `SARVAM_API_KEY`, `DEEPGRAM_API_KEY`, or `GOOGLE_TRANSLATE_API_KEY` into `mobile/.env` or `EXPO_PUBLIC_*` variables.
