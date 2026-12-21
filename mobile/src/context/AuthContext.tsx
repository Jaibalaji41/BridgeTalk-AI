import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from 'react';
import { Platform } from 'react-native';
import * as SecureStore from 'expo-secure-store';

import {
  SAMPLE_CALLS,
  SAMPLE_CONTACTS,
  SAMPLE_CURRENT_USER,
} from '../data/mockData';
import { apiClient, setTokenRefreshHandler } from '../services/api';
import {
  CallSessionItem,
  ContactItem,
  LanguagePreference,
  SupportedLanguageCode,
  UserAccount,
} from '../types/domain';

const ACCESS_TOKEN_KEY = 'bridgetalk_access_token';
const REFRESH_TOKEN_KEY = 'bridgetalk_refresh_token';

const memoryStorage: Record<string, string> = {};

async function saveItem(key: string, value: string): Promise<void> {
  if (Platform.OS === 'web') {
    memoryStorage[key] = value;
    return;
  }
  await SecureStore.setItemAsync(key, value);
}

async function readItem(key: string): Promise<string | null> {
  if (Platform.OS === 'web') {
    return memoryStorage[key] ?? null;
  }
  return SecureStore.getItemAsync(key);
}

async function removeItem(key: string): Promise<void> {
  if (Platform.OS === 'web') {
    delete memoryStorage[key];
    return;
  }
  await SecureStore.deleteItemAsync(key);
}

interface AuthContextValue {
  user: UserAccount | null;
  accessToken: string | null;
  isHydrating: boolean;
  isPreviewMode: boolean;
  contacts: ContactItem[];
  calls: CallSessionItem[];
  hasSeenOnboarding: boolean;
  completeIntroOnboarding: () => void;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    email: string;
    username: string;
    full_name: string;
    password: string;
    spoken_language_code: SupportedLanguageCode;
  }) => Promise<void>;
  enterPreviewMode: () => void;
  logout: () => Promise<void>;
  updateProfileSetup: (payload: {
    full_name?: string;
    username?: string;
    bio?: string;
    status_message?: string;
    onboarding_completed?: boolean;
  }) => Promise<void>;
  updateLanguages: (payload: {
    spoken_language_code: SupportedLanguageCode;
    preferred_caption_language_code: SupportedLanguageCode;
    preferred_voice_output_language_code: SupportedLanguageCode;
    voice_gender_preference: 'neutral' | 'female' | 'male';
    auto_play_translated_audio: boolean;
    show_original_captions: boolean;
  }) => Promise<void>;
  refreshWorkspaceData: () => Promise<void>;
  toggleFavoriteContact: (contactId: string) => Promise<void>;
  addContactByUserId: (userId: string) => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserAccount | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [refreshToken, setRefreshToken] = useState<string | null>(null);
  const [isHydrating, setIsHydrating] = useState(true);
  const [isPreviewMode, setIsPreviewMode] = useState(false);
  const [hasSeenOnboarding, setHasSeenOnboarding] = useState(false);
  const [contacts, setContacts] = useState<ContactItem[]>([]);
  const [calls, setCalls] = useState<CallSessionItem[]>([]);

  const refreshTokenRef = useRef<string | null>(null);
  const refreshInFlightRef = useRef<Promise<string | null> | null>(null);

  useEffect(() => {
    refreshTokenRef.current = refreshToken;
  }, [refreshToken]);

  const clearLocalAuth = useCallback(async () => {
    await removeItem(ACCESS_TOKEN_KEY);
    await removeItem(REFRESH_TOKEN_KEY);
    setUser(null);
    setAccessToken(null);
    setRefreshToken(null);
    refreshTokenRef.current = null;
    setContacts([]);
    setCalls([]);
    setIsPreviewMode(false);
  }, []);

  const refreshSession = useCallback(async (): Promise<string | null> => {
    if (refreshInFlightRef.current) {
      return refreshInFlightRef.current;
    }

    const activeRefresh = refreshTokenRef.current || (await readItem(REFRESH_TOKEN_KEY));
    if (!activeRefresh) {
      return null;
    }

    const promise = (async () => {
      try {
        const pair = await apiClient.refresh(activeRefresh);
        setAccessToken(pair.access_token);
        setRefreshToken(pair.refresh_token);
        refreshTokenRef.current = pair.refresh_token;
        await saveItem(ACCESS_TOKEN_KEY, pair.access_token);
        await saveItem(REFRESH_TOKEN_KEY, pair.refresh_token);
        return pair.access_token;
      } catch {
        await clearLocalAuth();
        return null;
      } finally {
        refreshInFlightRef.current = null;
      }
    })();

    refreshInFlightRef.current = promise;
    return promise;
  }, [clearLocalAuth]);

  useEffect(() => {
    setTokenRefreshHandler(refreshSession);
    return () => setTokenRefreshHandler(null);
  }, [refreshSession]);

  const loadBackendData = useCallback(async (token: string) => {
    const [fetchedContacts, fetchedCalls] = await Promise.all([
      apiClient.getContacts(token),
      apiClient.getCalls(token),
    ]);
    setContacts(fetchedContacts);
    setCalls(fetchedCalls);
  }, []);

  useEffect(() => {
    let active = true;
    async function hydrate() {
      try {
        const storedAccess = await readItem(ACCESS_TOKEN_KEY);
        const storedRefresh = await readItem(REFRESH_TOKEN_KEY);
        if (storedRefresh) {
          setRefreshToken(storedRefresh);
          refreshTokenRef.current = storedRefresh;
        }

        let usableToken = storedAccess;
        if (!usableToken && storedRefresh) {
          usableToken = await refreshSession();
        }

        if (usableToken) {
          const me = await apiClient.getMe(usableToken);
          const latestToken = await readItem(ACCESS_TOKEN_KEY);
          if (!active) return;
          const finalToken = latestToken || usableToken;
          setAccessToken(finalToken);
          setUser(me);
          setHasSeenOnboarding(true);
          await loadBackendData(finalToken);
        }
      } catch {
        await clearLocalAuth();
      } finally {
        if (active) setIsHydrating(false);
      }
    }
    hydrate();
    return () => {
      active = false;
    };
  }, [clearLocalAuth, loadBackendData, refreshSession]);

  const persistAuth = useCallback(
    async (
      account: UserAccount,
      newAccess: string,
      newRefresh: string
    ) => {
      setIsPreviewMode(false);
      setUser(account);
      setAccessToken(newAccess);
      setRefreshToken(newRefresh);
      refreshTokenRef.current = newRefresh;
      setHasSeenOnboarding(true);
      await saveItem(ACCESS_TOKEN_KEY, newAccess);
      await saveItem(REFRESH_TOKEN_KEY, newRefresh);
      await loadBackendData(newAccess);
    },
    [loadBackendData]
  );

  const login = useCallback(
    async (email: string, password: string) => {
      const result = await apiClient.login({ email, password });
      await persistAuth(
        result.user,
        result.tokens.access_token,
        result.tokens.refresh_token
      );
    },
    [persistAuth]
  );

  const register = useCallback(
    async (payload: {
      email: string;
      username: string;
      full_name: string;
      password: string;
      spoken_language_code: SupportedLanguageCode;
    }) => {
      const result = await apiClient.register(payload);
      await persistAuth(
        result.user,
        result.tokens.access_token,
        result.tokens.refresh_token
      );
    },
    [persistAuth]
  );

  const enterPreviewMode = useCallback(() => {
    if (!__DEV__ && process.env.EXPO_PUBLIC_ENABLE_DEMO_PREVIEW !== 'true') {
      return;
    }
    setIsPreviewMode(true);
    setHasSeenOnboarding(true);
    setUser(SAMPLE_CURRENT_USER);
    setContacts(SAMPLE_CONTACTS);
    setCalls(SAMPLE_CALLS);
    setAccessToken(null);
    setRefreshToken(null);
  }, []);

  const logout = useCallback(async () => {
    if (accessToken && !isPreviewMode) {
      try {
        await apiClient.clearPushToken(accessToken);
      } catch {
        // Ignore push token cleanup errors
      }
      try {
        await apiClient.logout(accessToken, refreshToken);
      } catch {
        // Proceed with local session clearing even if server is unreachable
      }
    }
    await removeItem(ACCESS_TOKEN_KEY);
    await removeItem(REFRESH_TOKEN_KEY);
    setUser(null);
    setAccessToken(null);
    setRefreshToken(null);
    setContacts([]);
    setCalls([]);
    setIsPreviewMode(false);
  }, [accessToken, isPreviewMode, refreshToken]);

  const updateProfileSetup = useCallback(
    async (payload: {
      full_name?: string;
      username?: string;
      bio?: string;
      status_message?: string;
      onboarding_completed?: boolean;
    }) => {
      if (isPreviewMode || !accessToken) {
        setUser((prev) =>
          prev
            ? {
                ...prev,
                ...payload,
                updated_at: new Date().toISOString(),
              }
            : prev
        );
        return;
      }
      const updated = await apiClient.updateProfile(accessToken, payload);
      setUser(updated);
    },
    [accessToken, isPreviewMode]
  );

  const updateLanguages = useCallback(
    async (payload: {
      spoken_language_code: SupportedLanguageCode;
      preferred_caption_language_code: SupportedLanguageCode;
      preferred_voice_output_language_code: SupportedLanguageCode;
      voice_gender_preference: 'neutral' | 'female' | 'male';
      auto_play_translated_audio: boolean;
      show_original_captions: boolean;
    }) => {
      if (isPreviewMode || !accessToken) {
        setUser((prev) => {
          if (!prev) return prev;
          const updatedPref: LanguagePreference = {
            id: prev.language_preference?.id || 'preview-pref',
            user_id: prev.id,
            ...payload,
            updated_at: new Date().toISOString(),
          };
          return { ...prev, language_preference: updatedPref };
        });
        return;
      }
      const pref = await apiClient.updateLanguagePreferences(accessToken, payload);
      setUser((prev) => (prev ? { ...prev, language_preference: pref } : prev));
    },
    [accessToken, isPreviewMode]
  );

  const refreshWorkspaceData = useCallback(async () => {
    if (isPreviewMode || !accessToken) return;
    await loadBackendData(accessToken);
  }, [accessToken, isPreviewMode, loadBackendData]);

  const toggleFavoriteContact = useCallback(
    async (contactId: string) => {
      const target = contacts.find((c) => c.id === contactId);
      if (!target) return;
      const nextValue = !target.is_favorite;
      setContacts((prev) =>
        prev.map((c) => (c.id === contactId ? { ...c, is_favorite: nextValue } : c))
      );
      if (!isPreviewMode && accessToken) {
        await apiClient.updateContact(accessToken, contactId, {
          is_favorite: nextValue,
        });
      }
    },
    [accessToken, contacts, isPreviewMode]
  );

  const addContactByUserId = useCallback(
    async (userId: string) => {
      if (isPreviewMode || !accessToken) return;
      const created = await apiClient.addContact(accessToken, {
        contact_user_id: userId,
      });
      setContacts((prev) => [created, ...prev]);
    },
    [accessToken, isPreviewMode]
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        accessToken,
        isHydrating,
        isPreviewMode,
        contacts,
        calls,
        hasSeenOnboarding,
        completeIntroOnboarding: () => setHasSeenOnboarding(true),
        login,
        register,
        enterPreviewMode,
        logout,
        updateProfileSetup,
        updateLanguages,
        refreshWorkspaceData,
        toggleFavoriteContact,
        addContactByUserId,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return ctx;
}
