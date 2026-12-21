import { Platform } from 'react-native';
import Constants from 'expo-constants';
import * as Device from 'expo-device';
import * as Notifications from 'expo-notifications';

import { apiClient } from './api';
import { requestNotificationPermissionOnly } from './callPermissions';

export const INCOMING_CALL_CHANNEL_ID = 'incoming-calls';
export const INCOMING_CALL_CATEGORY_ID = 'INCOMING_CALL';

let handlerConfigured = false;

export function configureIncomingCallNotifications(): void {
  if (handlerConfigured || Platform.OS === 'web') return;
  handlerConfigured = true;

  Notifications.setNotificationHandler({
    handleNotification: async () => ({
      shouldShowAlert: true,
      shouldPlaySound: true,
      shouldSetBadge: true,
    }),
  });

  if (Platform.OS === 'android') {
    Notifications.setNotificationChannelAsync(INCOMING_CALL_CHANNEL_ID, {
      name: 'Incoming Calls',
      importance: Notifications.AndroidImportance.MAX,
      vibrationPattern: [0, 400, 250, 400],
      sound: 'default',
      lockscreenVisibility: Notifications.AndroidNotificationVisibility.PUBLIC,
      bypassDnd: true,
    }).catch(() => {});
  }

  Notifications.setNotificationCategoryAsync(INCOMING_CALL_CATEGORY_ID, [
    {
      identifier: 'ACCEPT_CALL',
      buttonTitle: 'Accept',
      options: { opensAppToForeground: true },
    },
    {
      identifier: 'REJECT_CALL',
      buttonTitle: 'Decline',
      options: { isDestructive: true, opensAppToForeground: false },
    },
  ]).catch(() => {});
}

export async function registerDevicePushToken(
  accessToken: string
): Promise<string | null> {
  if (Platform.OS === 'web' || !Device.isDevice) {
    return null;
  }

  configureIncomingCallNotifications();

  const granted = await requestNotificationPermissionOnly();
  if (!granted) {
    return null;
  }

  const candidateProjectId =
    process.env.EXPO_PUBLIC_EAS_PROJECT_ID ||
    Constants.expoConfig?.extra?.eas?.projectId ||
    Constants.easConfig?.projectId;

  const uuidPattern =
    /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
  if (!candidateProjectId || !uuidPattern.test(candidateProjectId.trim())) {
    // Valid EAS project UUID is required by Expo Push Token API on physical builds
    return null;
  }
  const projectId = candidateProjectId.trim();

  try {
    const tokenResponse = await Notifications.getExpoPushTokenAsync({ projectId });
    const token = tokenResponse.data;
    const platform = Platform.OS === 'ios' ? 'ios' : 'android';
    await apiClient.registerPushToken(accessToken, token, platform);
    return token;
  } catch {
    return null;
  }
}

export async function presentLocalIncomingCallNotification(params: {
  callId: string;
  callerName: string;
  callType: 'voice' | 'video';
}): Promise<void> {
  if (Platform.OS === 'web') return;
  configureIncomingCallNotifications();
  const label = params.callType === 'video' ? 'Video Call' : 'Voice Call';
  await Notifications.scheduleNotificationAsync({
    content: {
      title: `Incoming ${label}`,
      body: `${params.callerName} is calling you on BridgeTalk AI`,
      sound: 'default',
      categoryIdentifier: INCOMING_CALL_CATEGORY_ID,
      data: {
        type: 'incoming_call',
        call_id: params.callId,
        call_type: params.callType,
        caller_name: params.callerName,
      },
    },
    trigger: null,
  });
}
