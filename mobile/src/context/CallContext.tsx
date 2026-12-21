import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from 'react';
import { Alert, AppState, Platform } from 'react-native';
import { useRouter } from 'expo-router';
import * as Notifications from 'expo-notifications';

import { IncomingCallOverlay } from '../components/IncomingCallOverlay';
import { apiClient, ApiError } from '../services/api';
import {
  openSystemAppSettings,
  requestCallPermissions,
} from '../services/callPermissions';
import {
  configureIncomingCallNotifications,
  presentLocalIncomingCallNotification,
  registerDevicePushToken,
} from '../services/pushNotifications';
import { callSignalingClient } from '../services/signalingClient';
import {
  CallSessionItem,
  CallType,
  LiveKitTokenBundle,
  SignalingEvent,
} from '../types/domain';
import { useAuth } from './AuthContext';

export type CallLifecyclePhase =
  | 'idle'
  | 'outgoing_ringing'
  | 'incoming_ringing'
  | 'active'
  | 'ended';

interface CallContextValue {
  phase: CallLifecyclePhase;
  activeCall: CallSessionItem | null;
  livekitCredentials: LiveKitTokenBundle | null;
  signalingConnected: boolean;
  ringRemainingSeconds: number;
  callError: string | null;
  isActionBusy: boolean;
  startOutgoingCall: (calleeId: string, callType: CallType) => Promise<void>;
  acceptIncomingCall: (overrideCallId?: string) => Promise<void>;
  rejectIncomingCall: (overrideCallId?: string) => Promise<void>;
  cancelOutgoingCall: () => Promise<void>;
  endCurrentCall: (durationSeconds?: number) => Promise<void>;
  switchActiveCallType: (callType: CallType) => Promise<void>;
  refreshLiveKitToken: () => Promise<LiveKitTokenBundle | null>;
  clearCallState: () => void;
}

const CallContext = createContext<CallContextValue | undefined>(undefined);

const DEFAULT_RING_SECONDS = 45;

export function CallProvider({ children }: { children: React.ReactNode }) {
  const { user, accessToken, isPreviewMode, refreshWorkspaceData } = useAuth();
  const router = useRouter();

  const [phase, setPhase] = useState<CallLifecyclePhase>('idle');
  const [activeCall, setActiveCall] = useState<CallSessionItem | null>(null);
  const [livekitCredentials, setLivekitCredentials] =
    useState<LiveKitTokenBundle | null>(null);
  const [signalingConnected, setSignalingConnected] = useState(false);
  const [ringRemainingSeconds, setRingRemainingSeconds] =
    useState(DEFAULT_RING_SECONDS);
  const [callError, setCallError] = useState<string | null>(null);
  const [isActionBusy, setIsActionBusy] = useState(false);

  const activeCallRef = useRef<CallSessionItem | null>(null);
  const phaseRef = useRef<CallLifecyclePhase>('idle');

  useEffect(() => {
    activeCallRef.current = activeCall;
  }, [activeCall]);

  useEffect(() => {
    phaseRef.current = phase;
  }, [phase]);

  const clearCallState = useCallback(() => {
    setPhase('idle');
    setActiveCall(null);
    setLivekitCredentials(null);
    setCallError(null);
    setRingRemainingSeconds(DEFAULT_RING_SECONDS);
  }, []);

  const syncPendingIncomingCalls = useCallback(async () => {
    if (!accessToken || isPreviewMode) return;
    try {
      const pending = await apiClient.getPendingIncomingCalls(accessToken);
      if (pending.length > 0 && phaseRef.current === 'idle') {
        const latest = pending[0];
        setActiveCall(latest);
        setPhase('incoming_ringing');
        if (latest.ring_expires_at) {
          const remaining = Math.max(
            1,
            Math.ceil(
              (new Date(latest.ring_expires_at).getTime() - Date.now()) / 1000
            )
          );
          setRingRemainingSeconds(remaining);
        } else {
          setRingRemainingSeconds(DEFAULT_RING_SECONDS);
        }
      }
    } catch {
      // Ignore transient network errors during foreground sync
    }
  }, [accessToken, isPreviewMode]);

  // Connect WebSocket signaling + register push token when authenticated
  useEffect(() => {
    if (!user || !accessToken || isPreviewMode) {
      callSignalingClient.disconnect();
      setSignalingConnected(false);
      return;
    }

    configureIncomingCallNotifications();
    registerDevicePushToken(accessToken).catch(() => {});
    callSignalingClient.connect(accessToken);
    syncPendingIncomingCalls();

    const unsubConn = callSignalingClient.subscribeConnection(setSignalingConnected);
    const unsubEvents = callSignalingClient.subscribe((evt: SignalingEvent) => {
      if (evt.event === 'call.incoming') {
        const incoming = evt.data.call;
        if (phaseRef.current === 'idle') {
          setCallError(null);
          setActiveCall(incoming);
          setPhase('incoming_ringing');
          setRingRemainingSeconds(DEFAULT_RING_SECONDS);
          if (AppState.currentState !== 'active') {
            presentLocalIncomingCallNotification({
              callId: incoming.id,
              callerName: incoming.caller.full_name,
              callType: incoming.call_type,
            }).catch(() => {});
          }
        }
      } else if (evt.event === 'call.accepted') {
        const accepted = evt.data.call;
        if (activeCallRef.current?.id === accepted.id) {
          setActiveCall(accepted);
          setPhase('active');
        }
      } else if (evt.event === 'call.type_switched') {
        const switched = evt.data.call;
        if (activeCallRef.current?.id === switched.id) {
          setActiveCall(switched);
          const peer =
            switched.caller_id === user?.id ? switched.callee : switched.caller;
          const peerLang =
            switched.caller_id === user?.id
              ? switched.callee_language_code
              : switched.caller_language_code;
          router.replace({
            pathname:
              switched.call_type === 'video' ? '/call/video' : '/call/voice',
            params: {
              callId: switched.id,
              peerId: peer.id,
              peerName: peer.full_name,
              peerLang,
            },
          });
        }
      } else if (
        evt.event === 'call.rejected' ||
        evt.event === 'call.cancelled' ||
        evt.event === 'call.missed' ||
        evt.event === 'call.ended'
      ) {
        const eventCallId =
          'call' in evt.data && evt.data.call
            ? evt.data.call.id
            : 'call_id' in evt.data
            ? evt.data.call_id
            : undefined;
        if (activeCallRef.current?.id === eventCallId) {
          const reasonMap: Record<string, string> = {
            'call.rejected': 'Call declined by recipient.',
            'call.cancelled': 'Call cancelled by caller.',
            'call.missed': 'No answer — call timed out.',
            'call.ended': 'Call ended.',
          };
          setCallError(reasonMap[evt.event] || 'Call ended.');
          setPhase('ended');
          setLivekitCredentials(null);
          refreshWorkspaceData().catch(() => {});
        }
      }
    });

    const appStateSub = AppState.addEventListener('change', (nextState) => {
      if (nextState === 'active') {
        syncPendingIncomingCalls();
      }
    });

    return () => {
      unsubConn();
      unsubEvents();
      appStateSub.remove();
    };
  }, [
    accessToken,
    isPreviewMode,
    refreshWorkspaceData,
    syncPendingIncomingCalls,
    user,
  ]);

  // Ringing countdown timer & automatic missed-call reporting on expiry
  useEffect(() => {
    if (phase !== 'outgoing_ringing' && phase !== 'incoming_ringing') {
      return;
    }

    const interval = setInterval(() => {
      setRingRemainingSeconds((prev) => {
        if (prev <= 1) {
          clearInterval(interval);
          const current = activeCallRef.current;
          if (current && accessToken && !isPreviewMode) {
            apiClient
              .missCall(accessToken, current.id)
              .then(() => refreshWorkspaceData())
              .catch(() => {});
          }
          setCallError('No answer — call timed out.');
          setPhase('ended');
          setLivekitCredentials(null);
          return 0;
        }
        return prev - 1;
      });
    }, 1000);

    return () => clearInterval(interval);
  }, [accessToken, isPreviewMode, phase, refreshWorkspaceData]);

  const ensureMediaPermissionsOrAlert = useCallback(
    async (callType: CallType): Promise<boolean> => {
      const result = await requestCallPermissions(callType);
      if (!result.allRequiredGranted) {
        const missing = result.missingPermissions.join(' and ');
        Alert.alert(
          'Permissions Required',
          `BridgeTalk AI needs ${missing} access to start or answer a ${callType} call.`,
          [
            { text: 'Cancel', style: 'cancel' },
            {
              text: 'Open Settings',
              onPress: () => {
                openSystemAppSettings().catch(() => {});
              },
            },
          ]
        );
        return false;
      }
      return true;
    },
    []
  );

  const startOutgoingCall = useCallback(
    async (calleeId: string, callType: CallType) => {
      if (isPreviewMode || !accessToken) {
        Alert.alert(
          'Backend Required',
          'Real one-to-one LiveKit calling requires signing in to the FastAPI backend with LiveKit credentials configured.'
        );
        return;
      }

      const permitted = await ensureMediaPermissionsOrAlert(callType);
      if (!permitted) return;

      setIsActionBusy(true);
      setCallError(null);
      try {
        const action = await apiClient.createCall(accessToken, {
          callee_id: calleeId,
          call_type: callType,
          translation_mode: 'captions_and_voice',
        });

        setActiveCall(action.call);
        setLivekitCredentials(action.livekit);
        setRingRemainingSeconds(action.ring_timeout_seconds || DEFAULT_RING_SECONDS);
        setPhase('outgoing_ringing');

        if (!action.livekit) {
          setCallError(
            'LiveKit server credentials are not configured on the FastAPI backend.'
          );
        }

        router.push({
          pathname: callType === 'video' ? '/call/video' : '/call/voice',
          params: {
            callId: action.call.id,
            peerId: action.call.callee.id,
            peerName: action.call.callee.full_name,
            peerLang: action.call.callee_language_code,
          },
        });
      } catch (err) {
        const message =
          err instanceof ApiError
            ? err.detail
            : 'Unable to initiate call. Verify network connection.';
        Alert.alert('Call Failed', message);
      } finally {
        setIsActionBusy(false);
      }
    },
    [accessToken, ensureMediaPermissionsOrAlert, isPreviewMode, router]
  );

  const acceptIncomingCall = useCallback(
    async (overrideCallId?: string) => {
      const targetCallId = overrideCallId || activeCallRef.current?.id;
      if (!targetCallId || !accessToken || isPreviewMode) return;

      const targetType = activeCallRef.current?.call_type || 'voice';
      const permitted = await ensureMediaPermissionsOrAlert(targetType);
      if (!permitted) return;

      setIsActionBusy(true);
      setCallError(null);
      try {
        const action = await apiClient.acceptCall(accessToken, targetCallId);
        setActiveCall(action.call);
        setLivekitCredentials(action.livekit);
        setPhase('active');

        router.push({
          pathname:
            action.call.call_type === 'video' ? '/call/video' : '/call/voice',
          params: {
            callId: action.call.id,
            peerId: action.call.caller.id,
            peerName: action.call.caller.full_name,
            peerLang: action.call.caller_language_code,
          },
        });
      } catch (err) {
        const message =
          err instanceof ApiError
            ? err.detail
            : 'Unable to join LiveKit call room.';
        setCallError(message);
      } finally {
        setIsActionBusy(false);
      }
    },
    [accessToken, ensureMediaPermissionsOrAlert, isPreviewMode, router]
  );

  const rejectIncomingCall = useCallback(
    async (overrideCallId?: string) => {
      const targetCallId = overrideCallId || activeCallRef.current?.id;
      if (!targetCallId || !accessToken || isPreviewMode) {
        clearCallState();
        return;
      }

      setIsActionBusy(true);
      try {
        await apiClient.rejectCall(accessToken, targetCallId);
        await refreshWorkspaceData();
      } catch {
        // Clear overlay even if call already expired
      } finally {
        setIsActionBusy(false);
        clearCallState();
      }
    },
    [accessToken, clearCallState, isPreviewMode, refreshWorkspaceData]
  );

  const cancelOutgoingCall = useCallback(async () => {
    const current = activeCallRef.current;
    if (!current || !accessToken || isPreviewMode) {
      clearCallState();
      return;
    }

    setIsActionBusy(true);
    try {
      await apiClient.cancelCall(accessToken, current.id);
      await refreshWorkspaceData();
    } catch {
      // Ignore already-ended state
    } finally {
      setIsActionBusy(false);
      clearCallState();
    }
  }, [accessToken, clearCallState, isPreviewMode, refreshWorkspaceData]);

  const endCurrentCall = useCallback(
    async (durationSeconds?: number) => {
      const current = activeCallRef.current;
      if (!current || !accessToken || isPreviewMode) {
        clearCallState();
        return;
      }

      setIsActionBusy(true);
      try {
        await apiClient.endCall(accessToken, current.id, durationSeconds);
        await refreshWorkspaceData();
      } catch {
        // Ignore if peer already ended call
      } finally {
        setIsActionBusy(false);
        clearCallState();
      }
    },
    [accessToken, clearCallState, isPreviewMode, refreshWorkspaceData]
  );

  const refreshLiveKitToken = useCallback(async () => {
    const current = activeCallRef.current;
    if (!current || !accessToken || isPreviewMode) return null;
    try {
      const fresh = await apiClient.getCallToken(accessToken, current.id);
      setLivekitCredentials(fresh);
      return fresh;
    } catch {
      return null;
    }
  }, [accessToken, isPreviewMode]);

  const switchActiveCallType = useCallback(
    async (callType: CallType) => {
      const current = activeCallRef.current;
      if (!current || !accessToken || isPreviewMode) return;
      if (callType === 'video') {
        const permitted = await ensureMediaPermissionsOrAlert('video');
        if (!permitted) return;
      }
      try {
        const updated = await apiClient.switchCallType(
          accessToken,
          current.id,
          callType
        );
        setActiveCall(updated);
        const peer =
          updated.caller_id === user?.id ? updated.callee : updated.caller;
        const peerLang =
          updated.caller_id === user?.id
            ? updated.callee_language_code
            : updated.caller_language_code;
        router.replace({
          pathname: callType === 'video' ? '/call/video' : '/call/voice',
          params: {
            callId: updated.id,
            peerId: peer.id,
            peerName: peer.full_name,
            peerLang,
          },
        });
      } catch (err) {
        const message =
          err instanceof ApiError
            ? err.detail
            : 'Unable to switch call mode.';
        setCallError(message);
      }
    },
    [accessToken, ensureMediaPermissionsOrAlert, isPreviewMode, router, user?.id]
  );

  // Listen for notification taps / Accept / Decline actions (Android & iOS)
  useEffect(() => {
    if (Platform.OS === 'web' || !accessToken || isPreviewMode) return;

    const sub = Notifications.addNotificationResponseReceivedListener((response) => {
      const data = response.notification.request.content.data as
        | { type?: string; call_id?: string }
        | undefined;
      if (data?.type !== 'incoming_call' || !data.call_id) return;

      if (response.actionIdentifier === 'ACCEPT_CALL') {
        acceptIncomingCall(data.call_id);
      } else if (response.actionIdentifier === 'REJECT_CALL') {
        rejectIncomingCall(data.call_id);
      } else {
        syncPendingIncomingCalls();
      }
    });

    return () => sub.remove();
  }, [
    acceptIncomingCall,
    accessToken,
    isPreviewMode,
    rejectIncomingCall,
    syncPendingIncomingCalls,
  ]);

  return (
    <CallContext.Provider
      value={{
        phase,
        activeCall,
        livekitCredentials,
        signalingConnected,
        ringRemainingSeconds,
        callError,
        isActionBusy,
        startOutgoingCall,
        acceptIncomingCall,
        rejectIncomingCall,
        cancelOutgoingCall,
        endCurrentCall,
        switchActiveCallType,
        refreshLiveKitToken,
        clearCallState,
      }}
    >
      {children}
      <IncomingCallOverlay
        visible={phase === 'incoming_ringing' && activeCall !== null}
        call={activeCall}
        remainingSeconds={ringRemainingSeconds}
        busy={isActionBusy}
        error={callError}
        onAccept={() => acceptIncomingCall()}
        onReject={() => rejectIncomingCall()}
      />
    </CallContext.Provider>
  );
}

export function useCall(): CallContextValue {
  const ctx = useContext(CallContext);
  if (!ctx) {
    throw new Error('useCall must be used within a CallProvider');
  }
  return ctx;
}
