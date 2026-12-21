# BridgeTalk AI

BridgeTalk AI is a real-time multilingual voice and video communication application foundation built with **React Native (Expo + Expo Router + TypeScript)** on mobile and **Python FastAPI + PostgreSQL + SQLAlchemy + Alembic** on the backend.

Its core purpose is to enable two people speaking different languages to communicate seamlessly through **live translated captions** and **translated voice**, starting with six initial languages:
**English (`en`), Tamil (`ta`), Hindi (`hi`), Telugu (`te`), Malayalam (`ml`), and Kannada (`kn`)**.

> [!NOTE]
> **LiveKit Media, Real-Time Captions & Remaining Integration Boundaries**
> - **1-to-1 Voice & Video Calling**: Powered by `@livekit/react-native` and LiveKit Server/Cloud, with FastAPI handling WebSocket/Expo Push signaling and short-lived LiveKit token minting (audio/video streams never pass through FastAPI). Requires an **Expo Development Build** — see [LIVEKIT_CALLING_SETUP.md](docs/LIVEKIT_CALLING_SETUP.md).
> - **Real-Time Two-Way Translated Captions & Translated Audio**: Consent-gated backend LiveKit `AudioStream` worker + streaming ASR (`Sarvam AI saaras:v4` / `Deepgram nova-3`) + translation (`Sarvam mayura:v1` / `Google Translate v2`) + streaming TTS (`Sarvam bulbul:v4-flash`) published on separate per-recipient LiveKit audio tracks with `original` / `translated` / `both` listening modes and latency telemetry — see [REALTIME_CAPTIONS.md](docs/REALTIME_CAPTIONS.md).

---

## Repository Structure

```text
bridgetalk/
├── backend/                  # FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL
│   ├── alembic/              # Database migration environment and version scripts
│   ├── app/
│   │   ├── api/              # Versioned REST routes (/api/v1/*)
│   │   ├── core/             # Config, security (JWT/PBKDF2-bcrypt), dependencies
│   │   ├── db/               # SQLAlchemy Base, session, seed script
│   │   ├── models/           # SQLAlchemy ORM models
│   │   ├── schemas/          # Pydantic v2 request/response schemas
│   │   └── services/         # Modular business & stubbed translation/media interfaces
│   ├── tests/                # Pytest suite (auth, ownership, RBAC, preferences, calls)
│   ├── alembic.ini
│   ├── pyproject.toml
│   └── requirements.txt
├── mobile/                   # React Native + Expo + Expo Router + TypeScript
│   ├── app/                  # File-based Expo Router route groups
│   │   ├── (auth)/           # Splash, onboarding, login, register
│   │   ├── (onboarding)/     # Profile setup, language preferences
│   │   ├── (tabs)/           # Home, contacts, history, profile
│   │   ├── contacts/         # Contact detail view
│   │   └── call/             # Voice & video call room layouts
│   └── src/
│       ├── components/       # Reusable UI primitives & domain components
│       ├── constants/        # Design tokens (colors, typography, spacing, radii)
│       ├── context/          # Auth & session state provider
│       ├── data/             # Sample development fixtures & language catalog
│       ├── services/         # Typed API client + modular translation/call interfaces
│       └── types/            # Shared TypeScript domain contracts
├── docs/
│   ├── ANDROID_SETUP_GUIDE.md       # EAS dev build & 2-Android-device test guide
│   ├── API.md                       # REST & WebSocket endpoint documentation
│   ├── API_CONNECTION_TEST_REPORT.md # Live service connection diagnostic report
│   ├── CLOUD_DEPLOYMENT_GUIDE.md    # Render & Neon cloud deployment guide
│   ├── END_TO_END_TEST_REPORT.md    # Automated verification & bug-fix report
│   ├── ENVIRONMENT_CONFIGURATION.md # Backend & mobile .env reference
│   ├── KNOWN_ISSUES.md              # Current limitations & caveats
│   ├── LIVEKIT_CALLING_SETUP.md     # LiveKit setup & signaling checklist
│   ├── LOCAL_DEVELOPMENT_SETUP.md   # Local Windows setup & runbook
│   ├── PRODUCTION_READINESS.md      # Security, privacy & deployment guidance
│   ├── REALTIME_CAPTIONS.md         # Streaming ASR, translation & TTS docs
│   ├── REQUIRED_CREDENTIALS.md      # Required accounts, keys & security rules
│   ├── SCHEMA.md                    # PostgreSQL schema & Alembic migrations
│   └── SERVICE_CONNECTION_GUIDE.md  # External provider setup & diagnostic guide
└── docker-compose.yml        # Local PostgreSQL 16 + pgAdmin / backend setup
```

---

## Quick Start

### 1. Start PostgreSQL

```bash
docker compose up -d postgres
```

Or point `DATABASE_URL` in `backend/.env` to any local/hosted PostgreSQL 15+ instance.

### 2. Backend Setup (FastAPI + Alembic)

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env
alembic upgrade head
python -m app.db.seed
uvicorn app.main:app --reload --port 8000
```

Interactive OpenAPI docs are available at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

### 3. Mobile Setup (Expo + Expo Router)

```bash
cd mobile
npm install
copy .env.example .env
npx expo start
```

### 4. Running Backend Tests

```bash
cd backend
pytest
```
