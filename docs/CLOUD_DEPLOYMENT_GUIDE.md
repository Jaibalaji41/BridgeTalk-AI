# BridgeTalk AI — Cloud Deployment Guide (Render + Neon)

This guide covers deploying the **BridgeTalk AI** FastAPI backend to **Render** backed by **Neon** Managed PostgreSQL, without disturbing your local Docker PostgreSQL or local `.env` configuration.

---

## 1. Architecture & Platform Compatibility Check

| Component | Cloud Readiness Notes |
| --- | --- |
| **Entry point** | `app.main:app` (`backend/app/main.py`) |
| **Port binding** | Uses `$PORT` (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`) |
| **Neon `DATABASE_URL`** | [config.py](file:///c:/Users/HP/Desktop/bridgetalk/backend/app/core/config.py) normalizes `postgres://` and `postgresql://` to `postgresql+psycopg://` for `psycopg[binary]==3.2.3`. [env.py](file:///c:/Users/HP/Desktop/bridgetalk/backend/alembic/env.py) escapes `%` for `ConfigParser`. |
| **PostgreSQL SSL & Pooling** | [session.py](file:///c:/Users/HP/Desktop/bridgetalk/backend/app/db/session.py) enables `pool_pre_ping=True`, `pool_recycle=300`, `connect_timeout=10`, and defaults `sslmode="require"` on non-local hosts if omitted from `DATABASE_URL`. |
| **Health check** | `GET /api/v1/health` (exempt from rate limiting in [rate_limit.py](file:///c:/Users/HP/Desktop/bridgetalk/backend/app/core/rate_limit.py)). |
| **Reverse-proxy rate limit** | Reads client IP from `X-Forwarded-For` behind Render's TLS proxy. |
| **WebSockets & LiveKit workers** | Render terminates `wss://` to `/api/v1/calls/ws` cleanly, while `CallSignalingManager` and `CallCaptionWorker` run in-process `asyncio` tasks. **Must run `--workers 1`.** |
| **File storage** | Zero persistent local disk writes (transcripts & states persist in PostgreSQL/Neon; avatars use URLs or initials). |
| **Sarvam AI & LiveKit Cloud** | Uses outbound TLS (`httpx`, `websockets`, `livekit`), compatible with Render Linux Web Services. |

> [!IMPORTANT]
> **Single-Worker & Tier Constraints**:
> 1. Keep `--workers 1` (`uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1 ...`). Multi-worker or multi-instance scaling would isolate in-memory WebSocket signaling and LiveKit caption worker state across processes (future horizontal scaling requires Redis pub/sub + an external worker queue).
> 2. Avoid Render's **Free** tier for live two-device calling tests if possible: Free instances sleep after 15 minutes of inactivity (~30–50s cold wake breaks WebSocket signaling and incoming call ring delivery). Use **Starter** (`always-on`) or verify the service is warm before calling.

---

## 2. Step 1 — Create Neon Managed PostgreSQL Database

1. Sign in to [Neon Console](https://console.neon.tech) and create a new project (e.g., `bridgetalk-prod`) using PostgreSQL 16.
2. Copy the **Pooled** or **Direct** connection string from Neon → **Connection Details**. Neon URLs look like:
   ```text
   postgresql://<USER>:<PASSWORD>@<ENDPOINT>.neon.tech/<DB_NAME>?sslmode=require
   ```
   *(If running `alembic upgrade head` against a high-load Neon database, Neon's **Direct** non-pgbouncer endpoint avoids transaction-pooling DDL quirks; the BridgeTalk backend normalizes `postgresql://` to `postgresql+psycopg://` automatically.)*

---

## 3. Step 2 — Deploy FastAPI to Render

You can deploy either via the included Blueprint file ([render.yaml](file:///c:/Users/HP/Desktop/bridgetalk/render.yaml)) or manually in the Render Dashboard:

### Option A: Blueprint Deploy (`render.yaml`)
1. Push your repository to GitHub (confirm `.gitignore` still excludes `.env`).
2. In Render Dashboard → **New +** → **Blueprint** → select your repository.
3. Render detects `render.yaml` (`rootDir: backend`, `healthCheckPath: /api/v1/health`, `--workers 1`).
4. Enter all `sync: false` secrets when prompted (listed in Section 4).

### Option B: Manual Web Service
- **Root Directory**: `backend`
- **Runtime**: Python 3 (`PYTHON_VERSION=3.11.11`)
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**:
  ```bash
  alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1 --proxy-headers --forwarded-allow-ips '*'
  ```
- **Health Check Path**: `/api/v1/health`

---

## 4. Required Cloud Environment Variables (Render Dashboard)

Never commit secrets to GitHub or `render.yaml`. Configure these inside **Render → Service → Environment**:

| Variable | Secret? | Example / Value | Purpose |
| --- | --- | --- | --- |
| `PYTHON_VERSION` | No | `3.11.11` | Matches tested Python runtime (`livekit` wheels) |
| `ENVIRONMENT` | No | `production` | Runtime environment label |
| `DEBUG` | No | `false` | Disables debug output |
| `DATABASE_URL` | **Yes** | `postgresql://...?sslmode=require` | Neon PostgreSQL connection URL |
| `SECRET_KEY` | **Yes** | Random 48+ char token | JWT access & refresh token signing key |
| `LIVEKIT_URL` | No/Env | `wss://<project>.livekit.cloud` | LiveKit Cloud server URL |
| `LIVEKIT_API_KEY` | **Yes** | LiveKit project API key | Mints short-lived room tokens & manages rooms |
| `LIVEKIT_API_SECRET` | **Yes** | LiveKit project API secret | Signs LiveKit room JWTs on backend only |
| `SARVAM_API_KEY` | **Yes** | Sarvam AI subscription key | Streaming ASR (`saaras:v4`), MT (`mayura:v1`), TTS (`bulbul:v4-flash`) |
| `CORS_ORIGINS` | No | `["http://localhost:8081"]` | JSON array of allowed web origins (native Android bypasses CORS; add web URLs if needed) |
| `LIVEKIT_TOKEN_TTL_SECONDS` | No | `900` | Short-lived LiveKit token TTL (seconds) |
| `CALL_RING_TIMEOUT_SECONDS` | No | `45` | Ring expiration before missed call transition |
| `ASR_PROVIDER` / `TRANSLATION_PROVIDER` / `TTS_PROVIDER` | No | `sarvam` | Active speech/translation providers |
| `PROVIDER_TIMEOUT_SECONDS` | No | `8.0` | Timeout for upstream Sarvam/LiveKit API calls |
| `EXPO_PUSH_ACCESS_TOKEN` | **Yes (optional)** | Expo Push token | Only if Expo enhanced push security is enabled |

---

## 5. Safe Cloud Database Migration Procedure

`render.yaml`'s `startCommand` runs `alembic upgrade head` automatically before Uvicorn binds `$PORT`. If you prefer running migrations from a local shell or Render Shell before deploy:

1. Never use `stamp head`, drop tables, or reset Neon after data exists.
2. Check current revision first, then upgrade:
   ```powershell
   $env:DATABASE_URL="postgresql://<USER>:<PASSWORD>@<ENDPOINT>.neon.tech/<DB_NAME>?sslmode=require"
   cd C:\Users\HP\Desktop\bridgetalk\backend
   .\.venv\Scripts\alembic.exe current
   .\.venv\Scripts\alembic.exe upgrade head
   ```
   *(Clear `$env:DATABASE_URL` afterwards or close that PowerShell window so it does not linger in the shell session.)*
3. Verify live service readiness once deployed:
   - `GET https://<your-service>.onrender.com/api/v1/health` → `{"status":"ok","database":"connected",...}`
   - `GET https://<your-service>.onrender.com/api/v1/integrations/capabilities` → all subsystems `READY`

---

## 6. Pointing the Mobile App to Render (for EAS Preview APK)

Once Render is live and `/api/v1/health` returns `"database": "connected"`:

```powershell
cd C:\Users\HP\Desktop\bridgetalk\mobile
eas env:create --name EXPO_PUBLIC_API_URL --value https://<your-service>.onrender.com/api/v1 --environment preview --visibility plaintext --non-interactive
eas build --platform android --profile preview
```

Because `https://...` automatically maps `getSignalingWebSocketUrl` to `wss://<your-service>.onrender.com/api/v1/calls/ws`, physical Android phones on any Wi-Fi or 4G/5G cellular network can reach the backend without needing LAN IPs or cleartext HTTP.
