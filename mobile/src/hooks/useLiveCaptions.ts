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
  const [pipelineTelemetry, setPipelineTelemetry] = useState({
    livekitAudioReceived: false,
    workerConnected: false,
    asrConnected: false,
    transcriptReceived: false,
    translationCompleted: false,
    ttsGenerated: false,
    translatedAudioPublished: false,
    lastStageDetail: null as string | null,
    lastErrorStage: null as string | null,
    asrStatusLabel: 'Waiting for consent',
  });

  const seenFinalUtterancesRef = useRef<Set<string>>(new Set());
  const pendingConfigRefreshRef = useRef(false);

  const refreshConfig = useCallback(async () => {
    if (!callId || !accessToken || isPreviewMode) return;
    try {
      const res = await apiClient.getCallCaptionsConfig(accessToken, callId);
      setConfig(res);
    } catch (err) {
      setCaptionError(
        err instanceof ApiError
          ? err.detail
          : 'Unable to load speech caption configuration.'
      );
    }
  }, [accessToken, callId, isPreviewMode]);

  useEffect(() => {
    seenFinalUtterancesRef.current.clear();
    pendingConfigRefreshRef.current = false;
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
    setPipelineTelemetry({
      livekitAudioReceived: false,
      workerConnected: false,
      asrConnected: false,
      transcriptReceived: false,
      translationCompleted: false,
      ttsGenerated: false,
      translatedAudioPublished: false,
      lastStageDetail: null,
      lastErrorStage: null,
      asrStatusLabel: 'Waiting for consent',
    });
  }, [callId]);

  useEffect(() => {
    if (!callId || !accessToken || isPreviewMode) return;
    refreshConfig();
    const unsubConn = callSignalingClient.subscribeConnection((connected) => {
      if (connected) {
        refreshConfig();
      }
    });
    return () => {
      unsubConn();
    };
  }, [accessToken, callId, isPreviewMode, refreshConfig]);

  useEffect(() => {
    if (!callId || !accessToken || isPreviewMode) return;

    const unsubscribe = callSignalingClient.subscribe((evt: SignalingEvent) => {
      if (evt.event === 'signaling.connected') {
        refreshConfig();
      } else if (evt.event === 'caption.partial') {
        const data = evt.data;
        if (data.call_id !== callId) return;
        setPipelineTelemetry((prev) => ({
          ...prev,
          asrConnected: true,
          transcriptReceived: true,
          asrStatusLabel: 'Streaming ASR active',
        }));
        setPartialsBySpeaker((prev) => ({
          ...prev,
          [data.speaker_id]: data,
        }));
      } else if (evt.event === 'caption.translating') {
        const data = evt.data;
        if (data.call_id !== callId) return;
        setPipelineTelemetry((prev) => ({
          ...prev,
          transcriptReceived: true,
          asrStatusLabel: 'Translating speech',
        }));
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
        setPipelineTelemetry((prev) => ({
          ...prev,
          asrConnected: true,
          transcriptReceived: true,
          translationCompleted:
            data.translation_status === 'completed' ||
            prev.translationCompleted,
          asrStatusLabel: 'Streaming ASR active',
        }));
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
        setPipelineTelemetry((prev) => ({
          ...prev,
          lastErrorStage: evt.data.message,
          asrStatusLabel: evt.data.message.includes('ASR')
            ? 'ASR handshake error'
            : prev.asrStatusLabel,
        }));
        if (evt.data.utterance_id) {
          setTranslatingUtterances((prev) => {
            const next = { ...prev };
            delete next[evt.data.utterance_id!];
            return next;
          });
        }
      } else if (evt.event === 'caption.debug') {
        if (evt.data.call_id !== callId) return;
        const { stage, detail } = evt.data;
        setPipelineTelemetry((prev) => ({
          ...prev,
          workerConnected:
            stage === 'worker_joined' ? true : prev.workerConnected,
          livekitAudioReceived:
            stage === 'mic_audio_received' ? true : prev.livekitAudioReceived,
          asrConnected:
            stage === 'asr_connected'
              ? true
              : stage === 'asr_failed'
              ? false
              : prev.asrConnected,
          transcriptReceived:
            stage === 'transcript_received' ? true : prev.transcriptReceived,
          translatedAudioPublished:
            stage === 'tts_track_published' || stage === 'tts_audio_pushed'
              ? true
              : prev.translatedAudioPublished,
          lastStageDetail: detail,
          lastErrorStage: stage === 'asr_failed' ? detail : prev.lastErrorStage,
          asrStatusLabel:
            stage === 'asr_connecting'
              ? 'Connecting ASR...'
              : stage === 'asr_connected'
              ? 'ASR connected'
              : stage === 'asr_failed'
              ? 'ASR connection failed'
              : prev.asrStatusLabel,
        }));
      } else if (evt.event === 'caption.settings_updated') {
        if (evt.data.call_id !== callId) return;
        const updatedState = evt.data.state;
        setConfig((prev) => {
          if (!prev) {
            if (!pendingConfigRefreshRef.current) {
              pendingConfigRefreshRef.current = true;
              refreshConfig().finally(() => {
                pendingConfigRefreshRef.current = false;
              });
            }
            return prev;
          }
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
        setPipelineTelemetry((prev) => ({
          ...prev,
          ttsGenerated: true,
        }));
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
  }, [accessToken, callId, isPreviewMode, refreshConfig, user?.id]);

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

  const enableCaptionsAndVoice = useCallback(
    () =>
      updateSettings({
        speech_processing_consent: true,
        captions_enabled: true,
        voice_translation_consent: true,
        translated_audio_enabled: true,
        listening_mode: config?.self_state.listening_mode ?? 'both',
      }),
    [config?.self_state.listening_mode, updateSettings]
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
    peerSpokenLanguage: config?.peer_state.spoken_language_code ?? null,
    peerCaptionTargetLanguage:
      config?.peer_state.caption_target_language_code ?? null,
    pipelineTelemetry,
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
    refreshConfig,
    setSpeechConsent,
    setVoiceAudioConsentAndEnable,
    enableCaptionsAndVoice,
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
