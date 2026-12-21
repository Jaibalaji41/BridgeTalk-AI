# BridgeTalk AI — Android Development Build & Device Testing Guide

Because BridgeTalk AI uses `@livekit/react-native` and `@livekit/react-native-webrtc`, **Expo Go cannot run the calling features**. Both physical Android devices must run an **Expo Development Build**.

---

## 1. Prerequisites

- Node.js 20+ / npm 10+
- EAS CLI (`npm install -g eas-cli`) and an Expo account (`eas login`)
- Python 3.11+ and PostgreSQL 15+ (via Docker `docker compose up -d postgres` or managed Postgres)
- LiveKit Cloud project (or self-hosted LiveKit Server) with `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`
- Sarvam AI API key (`SARVAM_API_KEY`) for streaming ASR (`en, ta, hi, te, ml, kn`), translation, and TTS
- Two physical Android devices (Android 10+ recommended) on Wi-Fi or cellular data

---

## 2. Verified EAS & Native Configuration

- [mobile/app.json](file:///c:/Users/HP/Desktop/bridgetalk/mobile/app.json):
  - `newArchEnabled: false` (configured for `@livekit/react-native@2.7.6` + `@livekit/react-native-webrtc@125.0.12` compatibility on Expo SDK 52)
  - Plugins: `expo-router`, `expo-secure-store`, `expo-asset`, `expo-font`, `expo-notifications` (`defaultChannel: "incoming-calls"`), `@livekit/react-native-expo-plugin` (`android.audioType: "communication"`), `@config-plugins/react-native-webrtc`, `./plugins/withCleartextTraffic` (sets `android:usesCleartextTraffic="true"` for local LAN `http://`/`ws://` testing)
  - Android permissions: `CAMERA`, `RECORD_AUDIO`, `MODIFY_AUDIO_SETTINGS`, `BLUETOOTH`, `BLUETOOTH_CONNECT`, `POST_NOTIFICATIONS`, `WAKE_LOCK`, `INTERNET`, `ACCESS_NETWORK_STATE`
- [mobile/eas.json](file:///c:/Users/HP/Desktop/bridgetalk/mobile/eas.json):
  - `development` profile builds an internal Android `.apk` with `developmentClient: true` (connects to Metro via `npx expo start --dev-client`)
  - `preview` profile builds a standalone internal Android `.apk` with bundled JS (`developmentClient: false`) using configured `EXPO_PUBLIC_*` environment variables

---

## 3. Building & Installing the Android APK

1. **Install EAS CLI (if not installed) and sign in**:
   ```powershell
   npm install -g eas-cli
   cd C:\Users\HP\Desktop\bridgetalk\mobile
   npm install
   eas login
   eas init
   ```

2. **Build an Android Development Client APK (recommended for live Metro reloading & debugging)**:
   ```powershell
   eas build --platform android --profile development
   ```
   Or build a **standalone internal Preview APK** (bundles JavaScript cleanly without needing Metro running, using `mobile/.env` or EAS project env vars):
   ```powershell
   eas build --platform android --profile preview
   ```

> **Local Alternative** (only when Android Studio / Android SDK + JDK 17 are installed locally):
> ```powershell
> npx expo prebuild --platform android
> npx expo run:android
> ```

3. **Install the APK onto Physical Android Devices (Device A & Device B)**:
   - Open the EAS Build download link directly on each Android phone (enable **Install unknown apps** for your browser when prompted), **or** download the `.apk` to Windows and install over USB with ADB (enable **USB Debugging** in Android Developer Options):
   ```powershell
   adb install -r path\to\bridgetalk-android.apk
   ```

---

## 4. Starting the Backend & Metro Dev Server

### Terminal 1 — PostgreSQL & FastAPI
```bash
docker compose up -d postgres
cd backend
.\.venv\Scripts\activate   # or source .venv/bin/activate
alembic upgrade head
python -m app.db.seed
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### Terminal 2 — Expo Dev Server
Set `EXPO_PUBLIC_API_URL=http://<YOUR_LAN_IP>:8000/api/v1` in `mobile/.env` (or use an HTTPS/WSS tunnel for remote devices), then run:
```bash
cd mobile
npx expo start --dev-client
```

---

## 5. Two-Physical-Android-Device Test Protocol (Tamil ↔ Hindi)

- **Device A**: Register or sign in as User A (`ta` spoken, `hi` caption target).
- **Device B**: Register or sign in as User B (`hi` spoken, `ta` caption target).

Execute in order:
1. Confirm Home screen header reads `SIGNALING ONLINE` on both devices.
2. User A initiates a **Voice Call** to User B; grant Microphone & Notification permissions.
3. Confirm Device B shows the **Incoming Call** modal (or notification if backgrounded) and tap **Accept**.
4. Confirm both devices show `Connected` and hear original call audio clearly.
5. Tap **Enable Live Captions** (speech processing consent) on both devices.
6. User A speaks Tamil → confirm User A sees original Tamil partial/final captions and User B receives translated Hindi captions.
7. User B speaks Hindi → confirm User B sees original Hindi partial/final captions and User A receives translated Tamil captions.
8. Open **Voice AI** → grant **Voice Synthesis Consent** → enable **Translated Voice Audio**.
9. Confirm User B hears synthesized Hindi voice and User A hears synthesized Tamil voice, with synchronized `SPEAKING` highlight on the matching caption bubble.
10. Switch **Listening Channel Preference** between `Original Only`, `Translated Only`, and `Both (Ducked)` and adjust **Translated Voice Volume**.
11. Toggle **Translated Voice Audio** off without ending the call; confirm captions continue seamlessly.
12. Tap **Video** in the active voice call to switch to **Video Calling**; grant Camera permission; test mic mute, camera on/off, front/rear camera switch, and speaker/earpiece routing.
13. Briefly disable/re-enable Wi-Fi on one device; confirm LiveKit displays `Reconnecting...` and recovers.
14. Tap **End Call** and verify duration and status appear in **Call History** on both devices.
