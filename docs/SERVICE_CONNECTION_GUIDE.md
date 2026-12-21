# BridgeTalk AI — Service Connection Guide

This guide explains how to obtain, configure, and test every external service integration for **BridgeTalk AI** without exposing secrets in code or mobile bundles.

---

## 1. Required Credentials & Where to Obtain Them

| Service | Required Variables | Where to Obtain | Where to Configure |
| --- | --- | --- | --- |
| **App JWT Security** | `SECRET_KEY` | Generate locally: `python -c "import secrets; print(secrets.token_urlsafe(48))"` | `backend/.env` |
| **PostgreSQL** | `DATABASE_URL` | Docker (`docker compose up -d postgres`) or managed Postgres (Supabase, RDS, Neon) | `backend/.env` |
| **LiveKit Cloud / Server** | `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET` | [LiveKit Cloud](https://cloud.livekit.io) → Project → Settings → Keys | `backend/.env` |
| **Sarvam AI** (ASR + MT + TTS) | `SARVAM_API_KEY` | [Sarvam AI Dashboard](https://dashboard.sarvam.ai) → API Subscription Keys | `backend/.env` |
| **Deepgram** *(optional alt ASR)* | `DEEPGRAM_API_KEY` | Deepgram Console (only if `ASR_PROVIDER=deepgram`) | `backend/.env` |
| **Google Cloud Translate** *(optional alt MT)* | `GOOGLE_TRANSLATE_API_KEY` | Google Cloud Console (only if `TRANSLATION_PROVIDER=google`) | `backend/.env` |
| **Expo / EAS Push** | `EXPO_PUBLIC_EAS_PROJECT_ID`, optional `EXPO_PUSH_ACCESS_TOKEN` | `eas init` inside `mobile/` + Expo Dashboard | `mobile/.env` / `backend/.env` |

---

## 2. Step-by-Step Configuration

1. **Create `backend/.env` from template**:
   ```powershell
   cd C:\Users\HP\Desktop\bridgetalk\backend
   copy .env.example .env
   ```
   Fill in `DATABASE_URL`, `SECRET_KEY`, `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`, and `SARVAM_API_KEY`.

2. **Create `mobile/.env` from template**:
   ```powershell
   cd C:\Users\HP\Desktop\bridgetalk\mobile
   copy .env.example .env
   ```
   Set `EXPO_PUBLIC_API_URL=http://<YOUR_PC_LAN_IP>:8000/api/v1` and `EXPO_PUBLIC_EAS_PROJECT_ID`.

3. **Verify Language & Audio Format Support (Sarvam AI)**:
   - Supported BridgeTalk codes: `en` (`en-IN`), `ta` (`ta-IN`), `hi` (`hi-IN`), `te` (`te-IN`), `ml` (`ml-IN`), `kn` (`kn-IN`).
   - Streaming ASR (`wss://api.sarvam.ai/speech-to-text-realtime/ws`, `saaras:v4`): `16000Hz` mono PCM16 (`pcm_s16le`), `Api-Subscription-Key` header.
   - Text Translation (`https://api.sarvam.ai/translate`, `mayura:v1`): `api-subscription-key` header.
   - Streaming TTS (`wss://api.sarvam.ai/text-to-speech/ws`, `bulbul:v4-flash`): `linear16` at `16000Hz` using distinct non-cloned studio voices (`SARVAM_STUDIO_VOICES`).

---

## 3. How to Test Each Service Safely

BridgeTalk AI provides a safe live diagnostic script ([check_integrations.py](file:///c:/Users/HP/Desktop/bridgetalk/backend/scripts/check_integrations.py)) that reuses the exact production clients (`app.db.session`, `app.services.livekit_service`, `app.services.caption_providers`) and never prints secrets:

```powershell
cd C:\Users\HP\Desktop\bridgetalk\backend
.\.venv\Scripts\python.exe -m scripts.check_integrations
```

Optional JSON output:
```powershell
.\.venv\Scripts\python.exe -m scripts.check_integrations --json
```

You can also verify API health and subsystem readiness while FastAPI is running:
- `GET http://localhost:8000/api/v1/health`
- `GET http://localhost:8000/api/v1/integrations/capabilities`

---

## 4. Common Errors & Solutions

| Error | Cause | Solution |
| --- | --- | --- |
| `PostgreSQL: OperationalError` | Postgres container/service is stopped or `DATABASE_URL` port/credentials mismatch | Run `docker compose up -d postgres`, verify port `5432`, and run `alembic upgrade head`. |
| `alembic_version table missing` | Migrations have not been applied to the Postgres database | Run `.\.venv\Scripts\alembic.exe upgrade head` inside `backend/`. |
| `WAITING_FOR_CREDENTIALS` even after copying `.env` | Placeholder string (e.g., `your_sarvam_api_key`, `wss://your-project.livekit.cloud`) was not replaced | Replace template placeholder with your real key/URL in `backend/.env`. |
| `LiveKit API connection failed: 401/403` | `LIVEKIT_API_KEY` and `LIVEKIT_API_SECRET` mismatch or wrong project URL | Re-copy key & secret together from LiveKit Cloud Project Settings. |
| `Sarvam ASR/TTS WebSocket HTTP 401/403` | Invalid or expired `SARVAM_API_KEY` or insufficient quota | Verify `SARVAM_API_KEY` in Sarvam AI Dashboard and ensure `wss://api.sarvam.ai` is reachable. |
| `Sarvam Translate timed out` | Network latency exceeded `PROVIDER_TIMEOUT_SECONDS` (default `8.0`s) | Check outbound HTTPS connectivity or increase `PROVIDER_TIMEOUT_SECONDS` in `backend/.env`. |
| Mobile Android cannot connect to `localhost:8000` | Physical phone resolves `localhost` to itself | Set `EXPO_PUBLIC_API_URL=http://<PC_LAN_IP>:8000/api/v1`, start Uvicorn with `--host 0.0.0.0`, and open Windows Firewall TCP port `8000`. |
