import { registerGlobals } from '@livekit/react-native';

let initialized = false;

/**
 * Register LiveKit WebRTC globals once before any LiveKit room or track mounts.
 */
export function ensureLiveKitGlobalsRegistered(): void {
  if (initialized) return;
  registerGlobals();
  initialized = true;
}
