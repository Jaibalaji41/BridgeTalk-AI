import { Linking, PermissionsAndroid, Platform } from 'react-native';
import * as Notifications from 'expo-notifications';

import { CallType } from '../types/domain';

export interface CallPermissionResult {
  microphoneGranted: boolean;
  cameraGranted: boolean;
  notificationsGranted: boolean;
  allRequiredGranted: boolean;
  missingPermissions: string[];
}

/**
 * Request runtime permissions for microphone, camera (for video calls),
 * and push notifications across Android and iOS.
 */
export async function requestCallPermissions(
  callType: CallType
): Promise<CallPermissionResult> {
  let microphoneGranted = true;
  let cameraGranted = callType !== 'video';
  let notificationsGranted = true;

  if (Platform.OS === 'android') {
    const permissionsToRequest: Array<
      typeof PermissionsAndroid.PERMISSIONS[keyof typeof PermissionsAndroid.PERMISSIONS]
    > = [PermissionsAndroid.PERMISSIONS.RECORD_AUDIO];

    if (callType === 'video') {
      permissionsToRequest.push(PermissionsAndroid.PERMISSIONS.CAMERA);
    }

    if (Number(Platform.Version) >= 33 && PermissionsAndroid.PERMISSIONS.POST_NOTIFICATIONS) {
      permissionsToRequest.push(PermissionsAndroid.PERMISSIONS.POST_NOTIFICATIONS);
    }

    const grantedMap = await PermissionsAndroid.requestMultiple(permissionsToRequest);
    microphoneGranted =
      grantedMap[PermissionsAndroid.PERMISSIONS.RECORD_AUDIO] ===
      PermissionsAndroid.RESULTS.GRANTED;

    if (callType === 'video') {
      cameraGranted =
        grantedMap[PermissionsAndroid.PERMISSIONS.CAMERA] ===
        PermissionsAndroid.RESULTS.GRANTED;
    }

    if (
      Number(Platform.Version) >= 33 &&
      PermissionsAndroid.PERMISSIONS.POST_NOTIFICATIONS
    ) {
      notificationsGranted =
        grantedMap[PermissionsAndroid.PERMISSIONS.POST_NOTIFICATIONS] ===
        PermissionsAndroid.RESULTS.GRANTED;
    }
  } else if (Platform.OS === 'ios') {
    const notifStatus = await Notifications.requestPermissionsAsync();
    notificationsGranted = notifStatus.status === 'granted';
    // iOS prompts for mic/camera natively when LiveKit/WebRTC acquires MediaStream
    microphoneGranted = true;
    cameraGranted = true;
  }

  const missingPermissions: string[] = [];
  if (!microphoneGranted) missingPermissions.push('Microphone');
  if (callType === 'video' && !cameraGranted) missingPermissions.push('Camera');

  return {
    microphoneGranted,
    cameraGranted,
    notificationsGranted,
    allRequiredGranted: missingPermissions.length === 0,
    missingPermissions,
  };
}

export async function requestNotificationPermissionOnly(): Promise<boolean> {
  if (Platform.OS === 'web') return false;

  if (Platform.OS === 'android' && Number(Platform.Version) >= 33) {
    const status = await PermissionsAndroid.request(
      PermissionsAndroid.PERMISSIONS.POST_NOTIFICATIONS
    );
    if (status !== PermissionsAndroid.RESULTS.GRANTED) {
      return false;
    }
  }

  const current = await Notifications.getPermissionsAsync();
  if (current.status === 'granted') return true;
  const requested = await Notifications.requestPermissionsAsync();
  return requested.status === 'granted';
}

export async function openSystemAppSettings(): Promise<void> {
  await Linking.openSettings();
}
