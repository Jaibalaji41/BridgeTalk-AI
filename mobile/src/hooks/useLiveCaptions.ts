import { useCallback, useEffect, useRef, useState } from 'react';

import { useAuth } from '../context/AuthContext';
import { apiClient, ApiError } from '../services/api';
import { callSignalingClient } from '../services/signalingClient';
import {
  CallCaptionsConfig,
  ListeningMode,
  LiveCaptionPayload,
  SignalingEvent,
  SupportedLanguageCode,
} from '../types/domain';

const MAX_FINAL_CAPTIONS = 30;

export function useLiveCaptions(callId?: string) {
  const { user, accessToken, isPreviewMode } = useAuth();

  const [config, setConfig] = useState<CallCaptionsConfig | null>(null);
  const [partialsBySpeaker, setPartialsBySpeaker] = useState<
    Record<string, LiveCaptionPayload>
  >({});
  const [finalCaptions, setFinalCaptions] = useState<LiveCaptionPayload[]>([]);
  const [translatingUtterances, setTranslatingUtterances] = useState<
    Record<string, boolean>
  >({});
  const [synthesizingUtterances, setSynthesizingUtterances] = useState<
    Record<string, boolean>
  >({});
  const [activeSpeakingUtteranceId, setActiveSpeakingUtteranceId] = useState<
    string | null
  >(null);
  const [lastTranslationLatencyMs, setLastTranslationLatencyMs] = useState<
    number | null
  >(null);
  const [lastTtsLatencyMs, setLastTtsLatencyMs] = useState<number | null>(null);
  const [captionError, setCaptionError] = useState<string | null>(null);
  const [ttsError, setTtsError] = useState<string | null>(null);
  const [updatingSettings, setUpdatingSettings] = useState(false);

  const seenFinalUtterancesRef = useRef<Set<string>>(new Set());

  useEffect(() => {
    seenFinalUtterancesRef.current.clear();
    setPartialsBySpeaker({});
    setFinalCaptions([]);
    setTranslatingUtterances({});
    setSynthesizingUtterances({});
    setActiveSpeakingUtteranceId(null);
    setLastTranslationLatencyMs(null);
    setLastTtsLatencyMs(null);
    setCaptionError(null);
    setTtsError(null);
    setConfig(null);
  }, [callId]);

  useEffect(() => {
    if (!callId || !accessToken || isPreviewMode) return;
    let active = true;
    apiClient
      .getCallCaptionsConfig(accessToken, callId)
      .then((res) => {
        if (active) setConfig(res);
      })
      .catch((err) => {
        if (!active) return;
        setCaptionError(
          err instanceof ApiError
            ? err.detail
            : 'Unable to load speech caption configuration.'
        );
      });
    return () => {
      active = false;
    };
  }, [accessToken, callId, isPreviewMode]);

  useEffect(() => {
    if (!callId || !accessToken || isPreviewMode) return;

    const unsubscribe = callSignalingClient.subscribe((evt: SignalingEvent) => {
      if (evt.event === 'caption.partial') {
        const data = evt.data;
        if (data.call_id !== callId) return;
        setPartialsBySpeaker((prev) => ({
          ...prev,
          [data.speaker_id]: data,
        }));
      } else if (evt.event === 'caption.translating') {
        const data = evt.data;
        if (data.call_id !== callId) return;
        setTranslatingUtterances((prev) => ({
          ...prev,
          [data.utterance_id]: true,
        }));
        setPartialsBySpeaker((prev) => ({
          ...prev,
          [data.speaker_id]: { ...data, translation_status: 'translating' },
        }));
      } else if (evt.event === 'caption.final') {
        const data = evt.data;
        if (data.call_id !== callId) return;
        const dedupeKey = `${data.speaker_id}:${data.utterance_id}`;
        if (seenFinalUtterancesRef.current.has(dedupeKey)) {
          return;
        }
        seenFinalUtterancesRef.current.add(dedupeKey);

        if (typeof data.translation_latency_ms === 'number') {
          setLastTranslationLatencyMs(data.translation_latency_ms);
        }

        setTranslatingUtterances((prev) => {
          if (!prev[data.utterance_id]) return prev;
          const next = { ...prev };
          delete next[data.utterance_id];
          return next;
        });

        setPartialsBySpeaker((prev) => {
          const currentPartial = prev[data.speaker_id];
          if (!currentPartial || currentPartial.utterance_id === data.utterance_id) {
            const next = { ...prev };
            delete next[data.speaker_id];
            return next;
          }
          return prev;
        });

        setFinalCaptions((prev) => {
          const next = [...prev, data];
          return next.slice(-MAX_FINAL_CAPTIONS);
        });
      } else if (evt.event === 'caption.error') {
        if (evt.data.call_id !== callId) return;
        setCaptionError(evt.data.message);
        if (evt.data.utterance_id) {
          setTranslatingUtterances((prev) => {
            const next = { ...prev };
            delete next[evt.data.utterance_id!];
            return next;
          });
        }
      } else if (evt.event === 'caption.settings_updated') {
        if (evt.data.call_id !== callId) return;
        const updatedState = evt.data.state;
        setConfig((prev) => {
          if (!prev) return prev;
          if (updatedState.user_id === user?.id) {
            return { ...prev, self_state: updatedState };
          }
          return { ...prev, peer_state: updatedState };
        });
      } else if (evt.event === 'tts.synthesizing') {
        if (evt.data.call_id !== callId) return;
        setSynthesizingUtterances((prev) => ({
          ...prev,
          [evt.data.utterance_id]: true,
        }));
      } else if (evt.event === 'tts.playing') {
        if (evt.data.call_id !== callId) return;
        setSynthesizingUtterances((prev) => {
          const next = { ...prev };
          delete next[evt.data.utterance_id];
          return next;
        });
        setActiveSpeakingUtteranceId(evt.data.utterance_id);
        if (typeof evt.data.first_audio_latency_ms === 'number') {
          setLastTtsLatencyMs(evt.data.first_audio_latency_ms);
        }
      } else if (evt.event === 'tts.completed' || evt.event === 'tts.cancelled') {
        if (evt.data.call_id !== callId) return;
        setSynthesizingUtterances((prev) => {
          const next = { ...prev };
          delete next[evt.data.utterance_id];
          return next;
        });
        setActiveSpeakingUtteranceId((curr) =>
          curr === evt.data.utterance_id ? null : curr
        );
      } else if (evt.event === 'tts.error') {
        if (evt.data.call_id !== callId) return;
        setSynthesizingUtterances((prev) => {
          const next = { ...prev };
          delete next[evt.data.utterance_id];
          return next;
        });
        setActiveSpeakingUtteranceId((curr) =>
          curr === evt.data.utterance_id ? null : curr
        );
        setTtsError(evt.data.message || 'Translated voice synthesis failed.');
      }
    });

    return unsubscribe;
  }, [accessToken, callId, isPreviewMode, user?.id]);

  const updateSettings = useCallback(
    async (payload: {
      speech_processing_consent?: boolean;
      voice_translation_consent?: boolean;
      spoken_language_code?: SupportedLanguageCode;
      caption_target_language_code?: SupportedLanguageCode;
      captions_enabled?: boolean;
      translated_audio_enabled?: boolean;
      listening_mode?: ListeningMode;
      translated_audio_volume?: number;
    }) => {
      if (!callId || !accessToken || isPreviewMode) return;
      setUpdatingSettings(true);
      setCaptionError(null);
      setTtsError(null);
      try {
        const updated = await apiClient.updateCallCaptionSettings(
          accessToken,
          callId,
          payload
        );
        setConfig(updated);
      } catch (err) {
        setCaptionError(
          err instanceof ApiError
            ? err.detail
            : 'Failed updating live translation settings.'
        );
      } finally {
        setUpdatingSettings(false);
      }
    },
    [accessToken, callId, isPreviewMode]
  );

  const setSpeechConsent = useCallback(
    (granted: boolean) =>
      updateSettings({
        speech_processing_consent: granted,
        captions_enabled: granted ? true : config?.self_state.captions_enabled,
      }),
    [config?.self_state.captions_enabled, updateSettings]
  );

  const setVoiceAudioConsentAndEnable = useCallback(
    (granted: boolean) =>
      updateSettings({
        speech_processing_consent: granted
          ? true
          : config?.self_state.speech_processing_consent,
        voice_translation_consent: granted,
        translated_audio_enabled: granted,
      }),
    [config?.self_state.speech_processing_consent, updateSettings]
  );

  const toggleCaptionsEnabled = useCallback(() => {
    const current = config?.self_state.captions_enabled ?? true;
    return updateSettings({ captions_enabled: !current });
  }, [config?.self_state.captions_enabled, updateSettings]);

  const toggleTranslatedAudioEnabled = useCallback(() => {
    const current = config?.self_state.translated_audio_enabled ?? false;
    return updateSettings({
      voice_translation_consent: !current ? true : config?.self_state.voice_translation_consent,
      translated_audio_enabled: !current,
    });
  }, [
    config?.self_state.translated_audio_enabled,
    config?.self_state.voice_translation_consent,
    updateSettings,
  ]);

  const setListeningMode = useCallback(
    (mode: ListeningMode) => updateSettings({ listening_mode: mode }),
    [updateSettings]
  );

  const setTranslatedAudioVolume = useCallback(
    (volume: number) => updateSettings({ translated_audio_volume: volume }),
    [updateSettings]
  );

  const updateInCallLanguages = useCallback(
    (spoken: SupportedLanguageCode, captionTarget: SupportedLanguageCode) =>
      updateSettings({
        spoken_language_code: spoken,
        caption_target_language_code: captionTarget,
      }),
    [updateSettings]
  );

  return {
    config,
    speechConsentGranted: config?.self_state.speech_processing_consent ?? false,
    voiceConsentGranted: config?.self_state.voice_translation_consent ?? false,
    peerConsentGranted: config?.peer_state.speech_processing_consent ?? false,
    captionsEnabled: config?.self_state.captions_enabled ?? true,
    translatedAudioEnabled: config?.self_state.translated_audio_enabled ?? false,
    listeningMode: config?.self_state.listening_mode ?? 'both',
    translatedAudioVolume: config?.self_state.translated_audio_volume ?? 1.0,
    spokenLanguage:
      config?.self_state.spoken_language_code ??
      user?.language_preference?.spoken_language_code ??
      'en',
    captionTargetLanguage:
      config?.self_state.caption_target_language_code ??
      user?.language_preference?.preferred_caption_language_code ??
      'en',
    partials: Object.values(partialsBySpeaker),
    finalCaptions,
    translatingInProgress: Object.keys(translatingUtterances).length > 0,
    synthesizingInProgress: Object.keys(synthesizingUtterances).length > 0,
    activeSpeakingUtteranceId,
    lastTranslationLatencyMs,
    lastTtsLatencyMs,
    captionError,
    ttsError,
    updatingSettings,
    setSpeechConsent,
    setVoiceAudioConsentAndEnable,
    toggleCaptionsEnabled,
    toggleTranslatedAudioEnabled,
    setListeningMode,
    setTranslatedAudioVolume,
    updateInCallLanguages,
    dismissError: () => {
      setCaptionError(null);
      setTtsError(null);
    },
  };
}
