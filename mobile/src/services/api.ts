import Constants from 'expo-constants';
import { Platform } from 'react-native';

import {
  AuthResponse,
  CallActionResponse,
  CallCaptionsConfig,
  CallSessionItem,
  CallTranscriptEntry,
  CallType,
  ContactItem,
  IntegrationSubsystem,
  LanguageItem,
  LanguagePreference,
  ListeningMode,
  LiveKitTokenBundle,
  SupportedLanguageCode,
  TokenPair,
  UserAccount,
  UserSummary,
} from '../types/domain';

const DEFAULT_LOCAL_PORT = 8000;
const PRODUCTION_API_BASE_URL = 'https://bridgetalk-ai.onrender.com/api/v1';

function extractDevHost(): string | null {
  const rawHostUri =
    Constants.expoConfig?.hostUri ||
    (Constants as unknown as { expoGoConfig?: { debuggerHost?: string } })
      .expoGoConfig?.debuggerHost;
  if (!rawHostUri) return null;
  const host = rawHostUri.split(':')[0]?.trim();
  if (!host || host === 'localhost' || host === '127.0.0.1') {
    return null;
  }
  return host;
}

export function resolveApiBaseUrl(): string {
  const configured = process.env.EXPO_PUBLIC_API_URL?.trim();
  const isLocalhostUrl =
    !configured ||
    /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?(\/|$)/i.test(configured);

  if (!isLocalhostUrl && configured) {
    return configured.replace(/\/$/, '');
  }

  // Non-dev (preview/production) builds never depend on localhost, 10.0.2.2, or LAN hosts
  if (!__DEV__) {
    return PRODUCTION_API_BASE_URL;
  }

  if (Platform.OS !== 'web') {
    const metroHost = extractDevHost();
    if (metroHost) {
      return `http://${metroHost}:${DEFAULT_LOCAL_PORT}/api/v1`;
    }
    if (Platform.OS === 'android') {
      return `http://10.0.2.2:${DEFAULT_LOCAL_PORT}/api/v1`;
    }
  }

  return (configured || `http://localhost:${DEFAULT_LOCAL_PORT}/api/v1`).replace(
    /\/$/,
    ''
  );
}

export const API_BASE_URL = resolveApiBaseUrl();

export function getSignalingWebSocketUrl(accessToken: string): string {
  const configuredWs = process.env.EXPO_PUBLIC_WS_URL?.trim();
  const base = configuredWs
    ? configuredWs.replace(/\/$/, '')
    : API_BASE_URL.replace(/^http:/, 'ws:').replace(/^https:/, 'wss:').replace(/\/$/, '');
  return `${base}/calls/ws?token=${encodeURIComponent(accessToken)}`;
}

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

type RefreshTokenHandler = () => Promise<string | null>;
let refreshHandler: RefreshTokenHandler | null = null;

export function setTokenRefreshHandler(handler: RefreshTokenHandler | null): void {
  refreshHandler = handler;
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  accessToken?: string | null,
  allowRefresh = true
): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string>) || {}),
  };

  if (accessToken) {
    headers.Authorization = `Bearer ${accessToken}`;
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  if (
    response.status === 401 &&
    allowRefresh &&
    accessToken &&
    refreshHandler &&
    !path.startsWith('/auth/login') &&
    !path.startsWith('/auth/register') &&
    !path.startsWith('/auth/refresh')
  ) {
    const freshAccessToken = await refreshHandler();
    if (freshAccessToken) {
      return request<T>(path, options, freshAccessToken, false);
    }
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const text = await response.text();
  const data = text ? JSON.parse(text) : null;

  if (!response.ok) {
    const detail =
      data?.detail ||
      (typeof data === 'string' ? data : 'Request failed. Please try again.');
    throw new ApiError(response.status, detail);
  }

  return data as T;
}

export const apiClient = {
  // Authentication
  register(payload: {
    email: string;
    username: string;
    full_name: string;
    password: string;
    spoken_language_code: SupportedLanguageCode;
  }): Promise<AuthResponse> {
    return request<AuthResponse>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  login(payload: { email: string; password: string }): Promise<AuthResponse> {
    return request<AuthResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  refresh(refresh_token: string): Promise<TokenPair> {
    return request<TokenPair>('/auth/refresh', {
      method: 'POST',
      body: JSON.stringify({ refresh_token }),
    });
  },

  logout(accessToken: string, refresh_token?: string | null): Promise<{ revoked: boolean }> {
    return request<{ revoked: boolean }>(
      '/auth/logout',
      {
        method: 'POST',
        body: JSON.stringify({ refresh_token: refresh_token ?? null }),
      },
      accessToken
    );
  },

  getMe(accessToken: string): Promise<UserAccount> {
    return request<UserAccount>('/auth/me', {}, accessToken);
  },

  // Languages & Preferences
  getLanguages(): Promise<LanguageItem[]> {
    return request<LanguageItem[]>('/languages');
  },

  updateProfile(
    accessToken: string,
    payload: {
      full_name?: string;
      username?: string;
      bio?: string;
      status_message?: string;
      onboarding_completed?: boolean;
    }
  ): Promise<UserAccount> {
    return request<UserAccount>(
      '/users/me',
      {
        method: 'PATCH',
        body: JSON.stringify(payload),
      },
      accessToken
    );
  },

  updateLanguagePreferences(
    accessToken: string,
    payload: {
      spoken_language_code: SupportedLanguageCode;
      preferred_caption_language_code: SupportedLanguageCode;
      preferred_voice_output_language_code: SupportedLanguageCode;
      voice_gender_preference: 'neutral' | 'female' | 'male';
      auto_play_translated_audio: boolean;
      show_original_captions: boolean;
    }
  ): Promise<LanguagePreference> {
    return request<LanguagePreference>(
      '/users/me/preferences',
      {
        method: 'PUT',
        body: JSON.stringify(payload),
      },
      accessToken
    );
  },

  // Users & Contacts
  searchUsers(accessToken: string, query: string): Promise<UserSummary[]> {
    const encoded = encodeURIComponent(query);
    return request<UserSummary[]>(`/users/search?q=${encoded}`, {}, accessToken);
  },

  getUserSummary(accessToken: string, userId: string): Promise<UserSummary> {
    return request<UserSummary>(`/users/${userId}`, {}, accessToken);
  },

  getContacts(accessToken: string, query = ''): Promise<ContactItem[]> {
    const encoded = encodeURIComponent(query);
    return request<ContactItem[]>(`/contacts?q=${encoded}`, {}, accessToken);
  },

  addContact(
    accessToken: string,
    payload: { contact_user_id: string; nickname?: string; is_favorite?: boolean }
  ): Promise<ContactItem> {
    return request<ContactItem>(
      '/contacts',
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
      accessToken
    );
  },

  updateContact(
    accessToken: string,
    contactId: string,
    payload: { nickname?: string; is_favorite?: boolean; is_blocked?: boolean }
  ): Promise<ContactItem> {
    return request<ContactItem>(
      `/contacts/${contactId}`,
      {
        method: 'PATCH',
        body: JSON.stringify(payload),
      },
      accessToken
    );
  },

  // Calls & LiveKit Signaling
  getCalls(accessToken: string, callType?: CallType): Promise<CallSessionItem[]> {
    const qs = callType ? `?call_type=${callType}` : '';
    return request<CallSessionItem[]>(`/calls${qs}`, {}, accessToken);
  },

  getPendingIncomingCalls(accessToken: string): Promise<CallSessionItem[]> {
    return request<CallSessionItem[]>('/calls/incoming/pending', {}, accessToken);
  },

  createCall(
    accessToken: string,
    payload: {
      callee_id: string;
      call_type: CallType;
      translation_mode?: 'captions_only' | 'voice_only' | 'captions_and_voice';
    }
  ): Promise<CallActionResponse> {
    return request<CallActionResponse>(
      '/calls',
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
      accessToken
    );
  },

  inviteToCall(
    accessToken: string,
    callId: string,
    calleeId?: string
  ): Promise<CallActionResponse> {
    return request<CallActionResponse>(
      `/calls/${callId}/invite`,
      {
        method: 'POST',
        body: JSON.stringify({ callee_id: calleeId ?? null, resend: true }),
      },
      accessToken
    );
  },

  acceptCall(accessToken: string, callId: string): Promise<CallActionResponse> {
    return request<CallActionResponse>(
      `/calls/${callId}/accept`,
      { method: 'POST' },
      accessToken
    );
  },

  rejectCall(accessToken: string, callId: string): Promise<CallSessionItem> {
    return request<CallSessionItem>(
      `/calls/${callId}/reject`,
      { method: 'POST' },
      accessToken
    );
  },

  cancelCall(accessToken: string, callId: string): Promise<CallSessionItem> {
    return request<CallSessionItem>(
      `/calls/${callId}/cancel`,
      { method: 'POST' },
      accessToken
    );
  },

  missCall(accessToken: string, callId: string): Promise<CallSessionItem> {
    return request<CallSessionItem>(
      `/calls/${callId}/miss`,
      { method: 'POST' },
      accessToken
    );
  },

  endCall(
    accessToken: string,
    callId: string,
    durationSeconds?: number
  ): Promise<CallSessionItem> {
    return request<CallSessionItem>(
      `/calls/${callId}/end`,
      {
        method: 'POST',
        body: JSON.stringify({ duration_seconds: durationSeconds ?? null }),
      },
      accessToken
    );
  },

  getCallToken(accessToken: string, callId: string): Promise<LiveKitTokenBundle> {
    return request<LiveKitTokenBundle>(
      `/calls/${callId}/token`,
      { method: 'POST' },
      accessToken
    );
  },

  switchCallType(
    accessToken: string,
    callId: string,
    callType: CallType
  ): Promise<CallSessionItem> {
    return request<CallSessionItem>(
      `/calls/${callId}/switch-type`,
      {
        method: 'POST',
        body: JSON.stringify({ call_type: callType }),
      },
      accessToken
    );
  },

  blockUser(
    accessToken: string,
    targetUserId: string
  ): Promise<{ user_id: string; is_blocked: boolean }> {
    return request<{ user_id: string; is_blocked: boolean }>(
      `/users/block/${targetUserId}`,
      { method: 'POST' },
      accessToken
    );
  },

  unblockUser(
    accessToken: string,
    targetUserId: string
  ): Promise<{ user_id: string; is_blocked: boolean }> {
    return request<{ user_id: string; is_blocked: boolean }>(
      `/users/unblock/${targetUserId}`,
      { method: 'POST' },
      accessToken
    );
  },

  reportUser(
    accessToken: string,
    payload: {
      reported_user_id: string;
      reason: string;
      details?: string;
      call_session_id?: string;
      also_block?: boolean;
    }
  ): Promise<{ id: string; status: string }> {
    return request<{ id: string; status: string }>(
      '/users/report',
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
      accessToken
    );
  },

  registerPushToken(
    accessToken: string,
    expo_push_token: string,
    platform: 'android' | 'ios' | 'web'
  ): Promise<{ registered: boolean; platform: string }> {
    return request<{ registered: boolean; platform: string }>(
      '/users/me/push-token',
      {
        method: 'POST',
        body: JSON.stringify({ expo_push_token, platform }),
      },
      accessToken
    );
  },

  clearPushToken(accessToken: string): Promise<{ cleared: boolean }> {
    return request<{ cleared: boolean }>(
      '/users/me/push-token',
      { method: 'DELETE' },
      accessToken
    );
  },

  updateCall(
    accessToken: string,
    callId: string,
    payload: { status?: string; duration_seconds?: number }
  ): Promise<CallSessionItem> {
    return request<CallSessionItem>(
      `/calls/${callId}`,
      {
        method: 'PATCH',
        body: JSON.stringify(payload),
      },
      accessToken
    );
  },

  getCallTranscript(
    accessToken: string,
    callId: string
  ): Promise<CallTranscriptEntry[]> {
    return request<CallTranscriptEntry[]>(
      `/calls/${callId}/transcript`,
      {},
      accessToken
    );
  },

  getCallCaptionsConfig(
    accessToken: string,
    callId: string
  ): Promise<CallCaptionsConfig> {
    return request<CallCaptionsConfig>(
      `/calls/${callId}/captions/config`,
      {},
      accessToken
    );
  },

  updateCallCaptionSettings(
    accessToken: string,
    callId: string,
    payload: {
      speech_processing_consent?: boolean;
      voice_translation_consent?: boolean;
      spoken_language_code?: SupportedLanguageCode;
      caption_target_language_code?: SupportedLanguageCode;
      captions_enabled?: boolean;
      translated_audio_enabled?: boolean;
      listening_mode?: ListeningMode;
      translated_audio_volume?: number;
    }
  ): Promise<CallCaptionsConfig> {
    return request<CallCaptionsConfig>(
      `/calls/${callId}/captions/config`,
      {
        method: 'PATCH',
        body: JSON.stringify(payload),
      },
      accessToken
    );
  },

  getCapabilities(): Promise<{
    environment: string;
    supported_languages: string[];
    subsystems: IntegrationSubsystem[];
  }> {
    return request('/integrations/capabilities');
  },
};
