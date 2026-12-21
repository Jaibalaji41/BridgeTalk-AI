# BridgeTalk AI — Local Windows Development & Android Device Setup

This guide covers setting up **BridgeTalk AI** (`C:\Users\HP\Desktop\bridgetalk`) on **Windows** for local backend development and real Android device testing.

---

## 1. Required Software Installations

| Software | Recommended Version | Purpose |
| --- | --- | --- |
| **Python** | 3.11+ | FastAPI backend, SQLAlchemy, Alembic, LiveKit Python SDK |
| **Node.js & npm** | Node 20 LTS or 22+ (tested on Node v24.14.0 / npm 11.9.0) | Expo / React Native mobile toolchain & Metro bundler |
| **PostgreSQL 15/16** OR **Docker Desktop** | Docker Desktop (with Compose) or PostgreSQL 16 | Primary relational database (`bridgetalk_db`) |
| **Git** | Latest | Version control & EAS CLI integration |
| **EAS CLI** | `>= 12.0.0` (`npm install -g eas-cli`) | Building the Android Expo Development Build (`.apk`) |
| **Android Studio / SDK Platform-Tools (`adb`)** *(optional for cloud EAS builds, required for local `npx expo run:android`)* | Latest | USB debugging, logcat inspection, or local Android builds |

---

## 2. Install Project Dependencies

### Backend (`backend/`)
```powershell
cd C:\Users\HP\Desktop\bridgetalk\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Mobile (`mobile/`)
```powershell
cd C:\Users\HP\Desktop\bridgetalk\mobile
npm install
```

---

## 3. Configure Environment Variables

### A. Backend (`backend/.env`)
```powershell
cd C:\Users\HP\Desktop\bridgetalk\backend
copy .env.example .env
```
Open `backend/.env` and set:
- `DATABASE_URL` (matches `docker-compose.yml` defaults if using Docker)
- `SECRET_KEY` (generate a strong random value: `python -c "import secrets; print(secrets.token_urlsafe(48))"`)
- `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`
- `SARVAM_API_KEY`

See [REQUIRED_CREDENTIALS.md](file:///c:/Users/HP/Desktop/bridgetalk/docs/REQUIRED_CREDENTIALS.md) for where to obtain each credential.

### B. Mobile (`mobile/.env`)
Find your Windows machine's Wi-Fi IPv4 address using `ipconfig` (e.g., `192.168.1.42`):
```powershell
cd C:\Users\HP\Desktop\bridgetalk\mobile
copy .env.example .env
```
Edit `mobile/.env`:
```env
EXPO_PUBLIC_API_URL=http://192.168.1.42:8000/api/v1
EXPO_PUBLIC_WS_URL=ws://192.168.1.42:8000/api/v1
EXPO_PUBLIC_EAS_PROJECT_ID=your-eas-project-uuid
EXPO_PUBLIC_APP_ENV=development
EXPO_PUBLIC_ENABLE_DEMO_PREVIEW=false
```
> **Important**: Never use `localhost` in `mobile/.env` when testing on physical Android phones; `localhost` on Android refers to the phone itself. Allow inbound TCP ports `8000` (FastAPI) and `8081` (Metro) on your Private Windows Firewall profile if devices cannot connect over Wi-Fi.

---

## 4. Start PostgreSQL & Run Database Migrations

### Option A: Docker Compose (Recommended)
```powershell
cd C:\Users\HP\Desktop\bridgetalk
docker compose up -d postgres
```

### Option B: Local Windows PostgreSQL
Create database `bridgetalk_db` and user `bridgetalk` matching `DATABASE_URL` in `backend/.env`.

### Apply Alembic Migrations & Optional Sample Seed Data
```powershell
cd C:\Users\HP\Desktop\bridgetalk\backend
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m app.db.seed
```
`alembic upgrade head` runs revisions `0001` through `0005`, creating all 8 tables (`languages`, `users`, `user_language_preferences`, `contacts`, `call_sessions`, `call_participant_states`, `call_transcript_entries`, `revoked_tokens`, `user_reports`) and seeding the 6 initial languages (`en`, `ta`, `hi`, `te`, `ml`, `kn`).

---

## 5. Start FastAPI Backend

Run with `--host 0.0.0.0` so both Android devices on the LAN can reach REST and WebSocket endpoints (keep a single worker because WebSocket signaling and rate limiting are in-process):
```powershell
cd C:\Users\HP\Desktop\bridgetalk\backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000 --reload
```
Verify API docs at `http://localhost:8000/docs` and health at `http://localhost:8000/api/v1/health`.

---

## 6. Prepare Android Development Build

LiveKit React Native (`@livekit/react-native` + `@livekit/react-native-webrtc`) includes native Android WebRTC libraries and **will not run in Expo Go**. You must build an **Expo Development Build**:

### Cloud Build via EAS (No local Android Studio required)
```powershell
npm install -g eas-cli
eas login
cd C:\Users\HP\Desktop\bridgetalk\mobile
eas init
eas build --platform android --profile development
```
Copy the resulting Project ID from `eas init` into `EXPO_PUBLIC_EAS_PROJECT_ID` in `mobile/.env` (required for Expo Push tokens). Download and install the generated `.apk` onto **both Android test devices**.

### Alternative Local Build (Requires Android Studio + Android SDK)
```powershell
cd C:\Users\HP\Desktop\bridgetalk\mobile
npx expo prebuild --platform android
npx expo run:android
```

---

## 7. Start Expo Development Server

```powershell
cd C:\Users\HP\Desktop\bridgetalk\mobile
npx expo start --dev-client
```
Open the **BridgeTalk AI** development build app on both physical Android phones and scan the QR code (or connect via LAN URL) to begin testing.
