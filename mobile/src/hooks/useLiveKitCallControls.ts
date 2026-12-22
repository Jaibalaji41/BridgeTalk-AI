import { useCallback, useEffect, useState } from 'react';
import {
  isTrackReference,
  TrackReference,
  useConnectionState,
  useLocalParticipant,
  useRemoteParticipants,
  useTracks,
} from '@livekit/react-native';
import { ConnectionState, LocalVideoTrack, Track } from 'livekit-client';

const WORKER_IDENTITY_PREFIX = 'bt-caption-worker-';

export function formatCallDuration(totalSeconds: number): string {
  const mins = Math.floor(totalSeconds / 60);
  const secs = totalSeconds % 60;
  return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
}

/**
 * Reusable LiveKit in-room call controls hook.
 * Must be used inside a <LiveKitRoom> provider.
 */
export function useLiveKitCallControls(isVideoCall: boolean) {
  const connectionState = useConnectionState();
  const { localParticipant, isMicrophoneEnabled, isCameraEnabled, cameraTrack } =
    useLocalParticipant();
  const remoteParticipants = useRemoteParticipants();
  const cameraTracks = useTracks([Track.Source.Camera], { onlySubscribed: false });

  const [facingMode, setFacingMode] = useState<'user' | 'environment'>('user');
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [hasConnectedOnce, setHasConnectedOnce] = useState(false);

  const isConnected = connectionState === ConnectionState.Connected;
  const isReconnecting = connectionState === ConnectionState.Reconnecting;

  useEffect(() => {
    if (isConnected) {
      setHasConnectedOnce(true);
    }
  }, [isConnected]);

  // Call duration ticks ONLY once the real LiveKit room connection succeeds
  useEffect(() => {
    if (!isConnected) return;
    const timer = setInterval(() => {
      setElapsedSeconds((prev) => prev + 1);
    }, 1000);
    return () => clearInterval(timer);
  }, [isConnected]);

  const toggleMicrophone = useCallback(async () => {
    await localParticipant.setMicrophoneEnabled(!isMicrophoneEnabled);
  }, [isMicrophoneEnabled, localParticipant]);

  const toggleCamera = useCallback(async () => {
    if (!isVideoCall) return;
    await localParticipant.setCameraEnabled(!isCameraEnabled);
  }, [isCameraEnabled, isVideoCall, localParticipant]);

  const switchCamera = useCallback(async () => {
    if (!isVideoCall) return;
    const nextFacing = facingMode === 'user' ? 'environment' : 'user';
    const localVideoTrack = cameraTrack?.track as LocalVideoTrack | undefined;

    if (localVideoTrack) {
      try {
        await localVideoTrack.restartTrack({ facingMode: nextFacing });
        setFacingMode(nextFacing);
        return;
      } catch {
        // Fallback to react-native-webrtc native camera switch if available
        const mediaTrack = localVideoTrack.mediaStreamTrack as unknown as {
          _switchCamera?: () => void;
        };
        if (typeof mediaTrack?._switchCamera === 'function') {
          mediaTrack._switchCamera();
          setFacingMode(nextFacing);
        }
      }
    }
  }, [cameraTrack, facingMode, isVideoCall]);

  const localCameraTrackRef: TrackReference | undefined = cameraTracks.find(
    (ref): ref is TrackReference =>
      isTrackReference(ref) && ref.participant.isLocal
  );

  const remoteCameraTrackRef: TrackReference | undefined = cameraTracks.find(
    (ref): ref is TrackReference =>
      isTrackReference(ref) &&
      !ref.participant.isLocal &&
      !ref.participant.identity.startsWith(WORKER_IDENTITY_PREFIX)
  );

  // Exclude the backend translation worker so it is never mistaken for the human peer
  const humanRemoteParticipants = remoteParticipants.filter(
    (participant) => !participant.identity.startsWith(WORKER_IDENTITY_PREFIX)
  );
  const remoteParticipant = humanRemoteParticipants[0] ?? null;

  const statusLabel =
    connectionState === ConnectionState.Connected
      ? remoteParticipant
        ? 'Connected'
        : 'Waiting for participant...'
      : connectionState === ConnectionState.Reconnecting
      ? 'Reconnecting...'
      : connectionState === ConnectionState.Connecting
      ? 'Connecting to LiveKit...'
      : hasConnectedOnce
      ? 'Disconnected'
      : 'Preparing media...';

  return {
    connectionState,
    statusLabel,
    isConnected,
    isReconnecting,
    hasConnectedOnce,
    elapsedSeconds,
    formattedDuration: formatCallDuration(elapsedSeconds),
    isMicMuted: !isMicrophoneEnabled,
    isCameraEnabled,
    facingMode,
    remoteParticipant,
    localCameraTrackRef,
    remoteCameraTrackRef,
    toggleMicrophone,
    toggleCamera,
    switchCamera,
  };
}
