import { useCallback, useEffect, useState } from 'react';
import { Platform } from 'react-native';
import { AndroidAudioTypePresets, AudioSession } from '@livekit/react-native';

/**
 * Manages LiveKit native AudioSession lifecycle and earpiece/speakerphone switching.
 */
export function useAudioRouting(defaultToSpeaker: boolean) {
  const [speakerEnabled, setSpeakerEnabled] = useState(defaultToSpeaker);
  const [availableOutputs, setAvailableOutputs] = useState<string[]>([]);

  useEffect(() => {
    if (Platform.OS === 'web') return;
    let active = true;

    async function start() {
      try {
        await AudioSession.configureAudio({
          android: {
            preferredOutputList: defaultToSpeaker
              ? ['bluetooth', 'headset', 'speaker', 'earpiece']
              : ['bluetooth', 'headset', 'earpiece', 'speaker'],
            audioTypeOptions: AndroidAudioTypePresets.communication,
          },
          ios: {
            defaultOutput: defaultToSpeaker ? 'speaker' : 'earpiece',
          },
        });
        await AudioSession.startAudioSession();
        const outputs = await AudioSession.getAudioOutputs();
        if (!active) return;
        setAvailableOutputs(outputs);

        if (Platform.OS === 'android') {
          const target = defaultToSpeaker ? 'speaker' : 'earpiece';
          if (outputs.includes(target)) {
            await AudioSession.selectAudioOutput(target);
          }
        } else if (Platform.OS === 'ios') {
          await AudioSession.selectAudioOutput(
            defaultToSpeaker ? 'force_speaker' : 'default'
          );
        }
      } catch {
        // Ignore audio routing initialization errors on unsupported targets
      }
    }

    start();

    return () => {
      active = false;
      AudioSession.stopAudioSession().catch(() => {});
    };
  }, [defaultToSpeaker]);

  const toggleSpeaker = useCallback(async () => {
    const nextSpeaker = !speakerEnabled;
    setSpeakerEnabled(nextSpeaker);

    if (Platform.OS === 'web') return;

    try {
      if (Platform.OS === 'android') {
        const target = nextSpeaker ? 'speaker' : 'earpiece';
        await AudioSession.selectAudioOutput(target);
      } else if (Platform.OS === 'ios') {
        await AudioSession.selectAudioOutput(
          nextSpeaker ? 'force_speaker' : 'default'
        );
      }
    } catch {
      // Revert visual state if native routing fails
      setSpeakerEnabled(!nextSpeaker);
    }
  }, [speakerEnabled]);

  return {
    speakerEnabled,
    availableOutputs,
    toggleSpeaker,
  };
}
