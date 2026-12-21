# LiveKit 1-to-1 Calling & Expo Development Build Guide

BridgeTalk AI implements real one-to-one voice and video calling using **LiveKit React Native SDK (`@livekit/react-native`)** and **LiveKit Server / Cloud**, with **FastAPI** handling only authentication, call signaling, push notifications, and short-lived LiveKit access token minting.

> **Important Architecture Guarantee**: Audio and video media streams flow directly between the two mobile clients and LiveKit Server/Cloud over WebRTC. Media never passes through FastAPI.

---

## 1. Environment Variables

### Backend (`backend/.env`)

```env
DATABASE_URL=postgresql+psycopg://bridgetalk:bridgetalk_dev_password@localhost:5432/bridgetalk_db
JWT_SECRET_KEY=replace-with-a-long-random-secret
CORS_ORIGINS=["http://localhost:8081","http://192.168.1.42:8081"]

# Required for LiveKit token minting
LIVEKIT_URL=wss://your-project.livekit.cloud
LIVEKIT_API_KEY=APIxxxxxxxxxxxx
LIVEKIT_API_SECRET=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
LIVEKIT_TOKEN_TTL_SECONDS=900
CALL_RING_TIMEOUT_SECONDS=45

# Optional: Expo Push access token (if enhanced push security is enabled)
EXPO_PUSH_ACCESS_TOKEN=
```

### Mobile (`mobile/.env`)

When testing on physical Android devices over Wi-Fi, `localhost` refers to the phone itself — use your development machine's LAN IP (or a public HTTPS/WSS tunnel):

```env
EXPO_PUBLIC_API_URL=http://192.168.1.42:8000/api/v1
# Optional; auto-derived from EXPO_PUBLIC_API_URL if omitted
EXPO_PUBLIC_WS_URL=ws://192.168.1.42:8000/api/v1
# Required for Expo Push Notifications on physical Android builds
EXPO_PUBLIC_EAS_PROJECT_ID=your-eas-project-uuid
```

---

## 2. EAS Development Build Requirements

`@livekit/react-native` and `@livekit/react-native-webrtc` include native Android/iOS WebRTC binaries and **cannot run in Expo Go**. You must build an **Expo Development Build**.

### Configured Expo Plugins (`mobile/app.json`)
- `@livekit/react-native-expo-plugin` (`android.audioType: "communication"`)
- `@config-plugins/react-native-webrtc`
- `expo-notifications` (`defaultChannel: "incoming-calls"`)
- `expo-secure-store` & `expo-router`
- Android permissions: `CAMERA`, `RECORD_AUDIO`, `MODIFY_AUDIO_SETTINGS`, `BLUETOOTH`, `BLUETOOTH_CONNECT`, `POST_NOTIFICATIONS`, `WAKE_LOCK`, `INTERNET`, `ACCESS_NETWORK_STATE`.

### Build Commands (EAS Cloud or Local Android Build)

1. Install EAS CLI and log in:
   ```bash
   npm install -g eas-cli
   eas login
   ```
2. Link project in `mobile/` (populates `extra.eas.projectId` if not already set):
   ```bash
   cd mobile
   eas init
   ```
3. Build Android development APK via EAS (`mobile/eas.json` -> `development` profile):
   ```bash
   eas build --platform android --profile development
   ```
   Or compile locally with Android Studio / Android SDK installed:
   ```bash
   npx expo prebuild --platform android
   npx expo run:android
   ```
4. Install the resulting `.apk` on **both physical Android devices**.
5. Start Metro dev server for the dev client:
   ```bash
   npx expo start --dev-client
   ```

---

## 3. Running Backend Services

```bash
docker compose up -d postgres
cd backend
alembic upgrade head
python -m app.db.seed
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Binding `--host 0.0.0.0` ensures both physical Android devices on the same LAN can reach FastAPI over `http://<LAN_IP>:8000`.

---

## 4. Two-Real-Android-Device Test Checklist

Seeded test accounts (`BridgeTalk123!`):
- **Device A**: `ananya@bridgetalk.ai` (Tamil)
- **Device B**: `rohan@bridgetalk.ai` (Hindi)

Verify all scenarios on the two devices:
1. **Permissions**: Sign in on Device A & B; verify prompt and grant for Microphone, Camera, and Notifications.
2. **Signaling Online**: Confirm Home screen shows `SIGNALING ONLINE` on both devices.
3. **Outgoing & Incoming Video Call**:
   - Device A calls Device B -> Device A shows `RINGING` countdown (`45s`).
   - Device B receives incoming call overlay (foreground) or high-priority Expo push notification (background).
   - Device B taps **Accept** -> both devices join the same `bt-<call_id>` LiveKit room; connection status shows `Connected` and duration timer begins ticking.
4. **In-Call Media Controls**:
   - Toggle **Mic mute/unmute** -> verify remote audio mutes/resumes.
   - Toggle **Camera enable/disable** -> verify remote PiP/stage updates.
   - Tap **Switch Camera** -> verify front/rear lens switches cleanly and self-PiP mirroring updates.
   - Toggle **Speaker / Earpiece** -> verify audio routing switches on Android.
5. **Reject, Cancel, & Timeout Missed Call**:
   - Device A calls Device B -> Device B taps **Decline** -> Device A shows declined and Call History logs `Declined`.
   - Device A calls Device B -> Device A taps **Cancel** before answer -> Device B dismisses overlay and Call History logs `Cancelled`.
   - Device A calls Device B -> wait 45s without answering -> both devices transition to `No answer — call timed out` and Call History logs `Missed`.
6. **Reconnection & Authorization**:
   - Briefly toggle Wi-Fi off/on during an active call -> verify LiveKit shows `Reconnecting...` and recovers.
   - Verify a 3rd account (`sneha@bridgetalk.ai`) calling `POST /api/v1/calls/{call_id}/token` receives `403 Forbidden`.
