import { useEffect } from 'react';
import { useRoomContext } from '@livekit/react-native';
import {
  RemoteAudioTrack,
  RemoteParticipant,
  RemoteTrackPublication,
  RoomEvent,
  Track,
} from 'livekit-client';

import { ListeningMode } from '../types/domain';

const TRANSLATED_TRACK_PREFIX = 'translated-audio-for-';
const WORKER_IDENTITY_PREFIX = 'bt-caption-worker-';

function setRemoteAudioVolume(track: RemoteAudioTrack | undefined, volume: number): void {
  if (!track) return;
  const mediaTrack = track.mediaStreamTrack as unknown as {
    _setVolume?: (v: number) => void;
  };
  if (typeof mediaTrack?._setVolume === 'function') {
    mediaTrack._setVolume(volume);
  }
  if (typeof track.setVolume === 'function') {
    try {
      track.setVolume(volume);
    } catch {
      // Web Audio API fallback may be unavailable on React Native
    }
  }
}

/**
 * Enforces separate original call audio vs synthesized translated audio channels:
 * - Never subscribes to the peer's translated audio track (`translated-audio-for-<peerId>`).
 * - Subscribes to `translated-audio-for-<currentUserId>` when translated audio is active.
 * - Applies `original` / `translated` / `both` listening mode and `translatedVolume`
 *   (with gentle ducking of original speech while translated TTS plays in `both` mode).
 */
export function useTranslatedAudioTrack({
  currentUserId,
  listeningMode,
  translatedVolume,
  translatedAudioEnabled,
  isSpeakingTranslatedAudio,
}: {
  currentUserId: string;
  listeningMode: ListeningMode;
  translatedVolume: number;
  translatedAudioEnabled: boolean;
  isSpeakingTranslatedAudio: boolean;
}) {
  const room = useRoomContext();

  useEffect(() => {
    if (!room || !currentUserId) return;

    const myTranslatedTrackName = `${TRANSLATED_TRACK_PREFIX}${currentUserId}`;

    const applyAudioMix = () => {
      for (const participant of room.remoteParticipants.values()) {
        const isWorker = participant.identity.startsWith(WORKER_IDENTITY_PREFIX);

        for (const pub of participant.audioTrackPublications.values()) {
          const trackName = pub.trackName || '';
          const remotePub = pub as RemoteTrackPublication;

          if (trackName.startsWith(TRANSLATED_TRACK_PREFIX)) {
            const isForMe = trackName === myTranslatedTrackName;
            const shouldSubscribe =
              isForMe &&
              translatedAudioEnabled &&
              listeningMode !== 'original';

            if (remotePub.isDesired !== shouldSubscribe) {
              remotePub.setSubscribed(shouldSubscribe);
            }

            if (remotePub.track && remotePub.track.kind === Track.Kind.Audio) {
              const targetVol = shouldSubscribe ? translatedVolume : 0.0;
              setRemoteAudioVolume(remotePub.track as RemoteAudioTrack, targetVol);
            }
          } else if (!isWorker) {
            // Human peer's original microphone audio channel
            if (remotePub.track && remotePub.track.kind === Track.Kind.Audio) {
              let originalVol = 1.0;
              if (listeningMode === 'translated' && translatedAudioEnabled) {
                originalVol = 0.0;
              } else if (
                listeningMode === 'both' &&
                translatedAudioEnabled &&
                isSpeakingTranslatedAudio
              ) {
                // Keep original speaker audible & distinguishable, gently ducked during TTS
                originalVol = 0.35;
              }
              setRemoteAudioVolume(remotePub.track as RemoteAudioTrack, originalVol);
            }
          }
        }
      }
    };

    applyAudioMix();

    const onTrackEvent = (
      _pub: RemoteTrackPublication,
      _participant: RemoteParticipant
    ) => {
      applyAudioMix();
    };

    room.on(RoomEvent.TrackPublished, onTrackEvent);
    room.on(RoomEvent.TrackSubscribed, applyAudioMix);
    room.on(RoomEvent.TrackUnsubscribed, applyAudioMix);

    return () => {
      room.off(RoomEvent.TrackPublished, onTrackEvent);
      room.off(RoomEvent.TrackSubscribed, applyAudioMix);
      room.off(RoomEvent.TrackUnsubscribed, applyAudioMix);
    };
  }, [
    currentUserId,
    isSpeakingTranslatedAudio,
    listeningMode,
    room,
    translatedAudioEnabled,
    translatedVolume,
  ]);
}
