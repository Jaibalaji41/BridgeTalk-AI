# BridgeTalk AI — Required Credentials & Secrets Guide

> [!CAUTION]
> Never commit `.env` files, paste real API keys into source code, or put backend secrets (`SECRET_KEY`, `LIVEKIT_API_SECRET`, `SARVAM_API_KEY`, `DEEPGRAM_API_KEY`, `GOOGLE_TRANSLATE_API_KEY`) into `mobile/.env` or `EXPO_PUBLIC_*` variables.

---

## 1. Backend Credentials (`backend/.env`)

| Credential / Variable | Required? | Where to Obtain | Purpose |
| --- | --- | --- | --- |
| `DATABASE_URL` | **Required** | Local Docker Compose (`docker-compose.yml`) or managed Postgres provider (RDS, Supabase, Neon, Railway) | PostgreSQL database connection for SQLAlchemy & Alembic |
| `SECRET_KEY` | **Required** | Generate locally: `python -c "import secrets; print(secrets.token_urlsafe(48))"` | Signs JWT access & refresh tokens (`HS256`) |
| `LIVEKIT_URL` | **Required for Calls** | LiveKit Cloud dashboard (`wss://<project>.livekit.cloud`) or self-hosted LiveKit Server | LiveKit room WebSocket endpoint for mobile & backend audio worker |
| `LIVEKIT_API_KEY` | **Required for Calls** | LiveKit Cloud Project Settings → Keys | Identifies your LiveKit project when minting short-lived tokens |
| `LIVEKIT_API_SECRET` | **Required for Calls** | LiveKit Cloud Project Settings → Keys | Signs short-lived (15m) LiveKit access tokens strictly on FastAPI |
| `SARVAM_API_KEY` | **Required for AI Captions & Translated Voice** | Sarvam AI Developer Portal (`api-subscription-key`) | Powers streaming ASR (`saaras:v4`), translation (`mayura:v1`), and streaming TTS (`bulbul:v4-flash`) across `en, ta, hi, te, ml, kn` |
| `DEEPGRAM_API_KEY` | Optional | Deepgram Console (only if setting `ASR_PROVIDER=deepgram`) | Alternative streaming STT (`nova-3`) |
| `GOOGLE_TRANSLATE_API_KEY` | Optional | Google Cloud Console (only if setting `TRANSLATION_PROVIDER=google`) | Alternative translation provider (Cloud Translation v2) |
| `EXPO_PUSH_ACCESS_TOKEN` | Optional | Expo Dashboard → Access Tokens | Optional bearer token if Expo Enhanced Push Security is enabled |

---

## 2. Mobile Public Configuration (`mobile/.env`)

These variables are compiled into the mobile client bundle and **must only contain non-secret identifiers/URLs**:

| Variable | Required? | Where to Obtain | Purpose |
| --- | --- | --- | --- |
| `EXPO_PUBLIC_API_URL` | **Required** | Local LAN IP (`http://<LAN_IP>:8000/api/v1`) or deployed HTTPS API domain | Base URL for FastAPI REST requests |
| `EXPO_PUBLIC_WS_URL` | Optional | Derived automatically from `EXPO_PUBLIC_API_URL` if blank | Override for `/api/v1/calls/ws` signaling WebSocket |
| `EXPO_PUBLIC_EAS_PROJECT_ID` | **Required for Push** | Generated when running `eas init` inside `mobile/` | Used by `Notifications.getExpoPushTokenAsync` on physical Android devices |

---

## 3. Additional Android Notification Setup (For Background Incoming Calls)

- **Expo Account & EAS**: Required to run `eas build --platform android --profile development` and issue Expo Push Tokens.
- **Firebase Cloud Messaging (FCM v1)** *(recommended for reliable Android background/killed-app push notifications)*: Upload your Firebase service account JSON via `eas credentials` for Android package `ai.bridgetalk.mobile`. Foreground incoming calls also arrive directly via the authenticated FastAPI WebSocket (`/api/v1/calls/ws`).
