import React, { useState } from 'react';
import {
  ActivityIndicator,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import {
  AlertCircle,
  AlertTriangle,
  Bug,
  CheckCircle2,
  Languages,
  ShieldCheck,
  Volume2,
  X,
  XCircle,
} from 'lucide-react-native';

import { Colors, Radii, Spacing, Typography } from '../constants/tokens';
import {
  CallCaptionsConfig,
  ListeningMode,
  LiveCaptionPayload,
  PipelineDebugState,
  SupportedLanguageCode,
} from '../types/domain';
import { InCallLanguageModal } from './InCallLanguageModal';
import { TranslatedAudioControlsModal } from './TranslatedAudioControlsModal';

interface LiveCaptionOverlayProps {
  currentUserId: string;
  config: CallCaptionsConfig | null;
  speechConsentGranted: boolean;
  voiceConsentGranted: boolean;
  peerConsentGranted: boolean;
  captionsEnabled: boolean;
  translatedAudioEnabled: boolean;
  listeningMode: ListeningMode;
  translatedAudioVolume: number;
  spokenLanguage: SupportedLanguageCode;
  captionTargetLanguage: SupportedLanguageCode;
  peerSpokenLanguage?: SupportedLanguageCode | null;
  pipelineDebug?: PipelineDebugState;
  partials: LiveCaptionPayload[];
  finalCaptions: LiveCaptionPayload[];
  translatingInProgress: boolean;
  synthesizingInProgress: boolean;
  activeSpeakingUtteranceId: string | null;
  lastTranslationLatencyMs: number | null;
  lastTtsLatencyMs: number | null;
  captionError: string | null;
  ttsError: string | null;
  updatingSettings: boolean;
  onSetConsent: (granted: boolean) => Promise<void>;
  onSetVoiceConsent: (granted: boolean) => Promise<void>;
  onEnableCaptionsAndVoice?: () => Promise<void>;
  onToggleTranslatedAudio: () => Promise<void>;
  onToggleCaptions: () => Promise<void>;
  onSelectListeningMode: (mode: ListeningMode) => Promise<void>;
  onChangeVolume: (volume: number) => Promise<void>;
  onUpdateLanguages: (
    spoken: SupportedLanguageCode,
    captionTarget: SupportedLanguageCode
  ) => Promise<void>;
  onDismissError: () => void;
}

export function LiveCaptionOverlay({
  currentUserId,
  config,
  speechConsentGranted,
  voiceConsentGranted,
  peerConsentGranted,
  captionsEnabled,
  translatedAudioEnabled,
  listeningMode,
  translatedAudioVolume,
  spokenLanguage,
  captionTargetLanguage,
  peerSpokenLanguage,
  pipelineDebug,
  partials,
  finalCaptions,
  translatingInProgress,
  synthesizingInProgress,
  activeSpeakingUtteranceId,
  lastTranslationLatencyMs,
  lastTtsLatencyMs,
  captionError,
  ttsError,
  updatingSettings,
  onSetConsent,
  onSetVoiceConsent,
  onEnableCaptionsAndVoice,
  onToggleTranslatedAudio,
  onToggleCaptions,
  onSelectListeningMode,
  onChangeVolume,
  onUpdateLanguages,
  onDismissError,
}: LiveCaptionOverlayProps) {
  const [langModalVisible, setLangModalVisible] = useState(false);
  const [audioModalVisible, setAudioModalVisible] = useState(false);
  const [debugExpanded, setDebugExpanded] = useState(false);

  const visibleFinals = finalCaptions.slice(-2);
  const providerReady =
    config === null ? true : config.asr_ready && config.translation_ready;
  const activeError = captionError || ttsError;
  const peerLangDisplay = (
    peerSpokenLanguage ||
    config?.peer_state.spoken_language_code ||
    captionTargetLanguage
  ).toUpperCase();
  const readLangDisplay = captionTargetLanguage.toUpperCase();

  return (
    <View style={styles.wrapper}>
      {!speechConsentGranted ? (
        <View style={styles.consentCard}>
          <View style={styles.consentHeader}>
            <ShieldCheck size={18} color={Colors.brandSecondary} />
            <Text style={styles.consentTitle}>
              Speech & Voice Translation Consent
            </Text>
          </View>
          <Text style={styles.consentBody}>
            Allow BridgeTalk AI to process speech for live translated captions (
            {spokenLanguage.toUpperCase()} ↔ {peerLangDisplay}) and studio
            voice output.
          </Text>
          <View style={styles.consentActions}>
            <Pressable
              disabled={updatingSettings}
              onPress={() =>
                onEnableCaptionsAndVoice
                  ? onEnableCaptionsAndVoice()
                  : onSetConsent(true)
              }
              style={styles.consentGrantBtn}
            >
              {updatingSettings ? (
                <ActivityIndicator size="small" color={Colors.textOnBrand} />
              ) : (
                <Text style={styles.consentGrantText}>
                  Enable Captions + Voice
                </Text>
              )}
            </Pressable>
            <Pressable
              disabled={updatingSettings}
              onPress={() => onSetConsent(true)}
              style={styles.langQuickBtn}
            >
              <Text style={styles.langQuickText}>CC Only</Text>
            </Pressable>
            <Pressable
              onPress={() => setLangModalVisible(true)}
              style={styles.langQuickBtn}
            >
              <Languages size={15} color={Colors.brandSecondary} />
              <Text style={styles.langQuickText}>
                {spokenLanguage.toUpperCase()}/{readLangDisplay}
              </Text>
            </Pressable>
            {pipelineDebug ? (
              <Pressable
                onPress={() => setDebugExpanded((prev) => !prev)}
                style={[
                  styles.langQuickBtn,
                  debugExpanded && styles.debugBtnActive,
                ]}
              >
                <Bug size={14} color={Colors.brandTeal} />
              </Pressable>
            ) : null}
          </View>
        </View>
      ) : (
        <View style={styles.activeBar}>
          <View style={styles.activeBarLeft}>
            <View style={styles.liveDot} />
            <Text style={styles.activeBarText} numberOfLines={1}>
              {spokenLanguage.toUpperCase()}↔{peerLangDisplay} (CC:
              {readLangDisplay}) •{' '}
              {translatedAudioEnabled
                ? `Voice:${listeningMode.toUpperCase()}`
                : 'Audio:Off'}{' '}
              • Peer:{peerConsentGranted ? 'On' : 'Off'}
            </Text>
          </View>
          <View style={styles.activeBarActions}>
            <Pressable
              onPress={() => setAudioModalVisible(true)}
              style={[
                styles.miniBtn,
                translatedAudioEnabled && styles.voiceActiveBtn,
              ]}
            >
              <Text
                style={[
                  styles.miniBtnText,
                  translatedAudioEnabled && { color: Colors.brandTeal },
                ]}
              >
                Voice AI
              </Text>
            </Pressable>
            <Pressable
              onPress={() => setLangModalVisible(true)}
              style={styles.miniBtn}
            >
              <Text style={styles.miniBtnText}>Lang</Text>
            </Pressable>
            {pipelineDebug ? (
              <Pressable
                onPress={() => setDebugExpanded((prev) => !prev)}
                style={[styles.miniBtn, debugExpanded && styles.voiceActiveBtn]}
              >
                <Text
                  style={[
                    styles.miniBtnText,
                    debugExpanded && { color: Colors.brandTeal },
                  ]}
                >
                  Debug
                </Text>
              </Pressable>
            ) : null}
            <Pressable
              disabled={updatingSettings}
              onPress={() => onSetConsent(false)}
              style={[styles.miniBtn, styles.revokeBtn]}
            >
              <Text style={styles.revokeBtnText}>Pause</Text>
            </Pressable>
          </View>
        </View>
      )}

      {debugExpanded && pipelineDebug ? (
        <PipelineDebugPanel
          debug={pipelineDebug}
          lastTranslationLatencyMs={lastTranslationLatencyMs}
          lastTtsLatencyMs={lastTtsLatencyMs}
        />
      ) : null}

      {speechConsentGranted && !providerReady ? (
        <View style={styles.errorBar}>
          <AlertTriangle size={16} color={Colors.warning} />
          <Text style={styles.warningText}>
            Backend ASR/Translation keys are not configured ({config?.asr_provider}).
          </Text>
        </View>
      ) : null}

      {activeError ? (
        <View style={styles.errorBar}>
          <AlertCircle size={16} color={Colors.danger} />
          <Text style={styles.errorText}>{activeError}</Text>
          <Pressable onPress={onDismissError} hitSlop={8}>
            <X size={16} color={Colors.textSecondary} />
          </Pressable>
        </View>
      ) : null}

      {translatingInProgress || synthesizingInProgress ? (
        <View style={styles.progressRow}>
          <ActivityIndicator size="small" color={Colors.brandSecondary} />
          <Text style={styles.progressText}>
            {synthesizingInProgress
              ? 'Synthesizing translated voice...'
              : 'Translating finalized speech...'}
          </Text>
        </View>
      ) : null}

      {captionsEnabled && (visibleFinals.length > 0 || partials.length > 0) ? (
        <ScrollView
          style={styles.feed}
          contentContainerStyle={styles.feedContent}
          showsVerticalScrollIndicator={false}
        >
          {visibleFinals.map((item) => {
            const isSelf = item.speaker_id === currentUserId;
            const showTranslated =
              !isSelf &&
              item.translation_status === 'completed' &&
              Boolean(item.translated_text);
            const isSpeakingThis =
              activeSpeakingUtteranceId !== null &&
              activeSpeakingUtteranceId === item.utterance_id;

            return (
              <View
                key={`${item.speaker_id}:${item.utterance_id}`}
                style={[
                  styles.finalCard,
                  isSpeakingThis && styles.speakingCard,
                ]}
              >
                <View style={styles.cardTop}>
                  <View style={styles.badgeGroup}>
                    <Text style={styles.finalBadge}>FINAL</Text>
                    {isSpeakingThis ? (
                      <View style={styles.speakingPill}>
                        <Volume2 size={10} color={Colors.brandTeal} />
                        <Text style={styles.speakingText}>SPEAKING</Text>
                      </View>
                    ) : null}
                  </View>
                  <Text style={styles.pairLabel}>
                    {isSelf ? 'YOU' : 'PEER'} •{' '}
                    {item.source_language_code.toUpperCase()}
                    {showTranslated
                      ? ` → ${item.target_language_code.toUpperCase()}`
                      : ''}
                    {typeof item.translation_latency_ms === 'number'
                      ? ` (${item.translation_latency_ms}ms)`
                      : ''}
                  </Text>
                </View>

                {showTranslated ? (
                  <>
                    <Text style={styles.translatedPrimary}>
                      {item.translated_text}
                    </Text>
                    <Text style={styles.originalSecondary}>
                      Original: {item.original_text}
                    </Text>
                  </>
                ) : (
                  <Text style={styles.translatedPrimary}>
                    {item.original_text}
                  </Text>
                )}

                {item.translation_status === 'failed' ? (
                  <Text style={styles.failedTag}>
                    Translation failed — showing original speech
                  </Text>
                ) : null}
              </View>
            );
          })}

          {partials.map((item) => {
            const isSelf = item.speaker_id === currentUserId;
            return (
              <View
                key={`partial:${item.speaker_id}:${item.utterance_id}`}
                style={styles.partialCard}
              >
                <View style={styles.cardTop}>
                  <Text style={styles.partialBadge}>
                    {item.translation_status === 'translating'
                      ? 'TRANSLATING'
                      : 'PARTIAL • LIVE'}
                  </Text>
                  <Text style={styles.pairLabel}>
                    {isSelf ? 'YOU' : 'PEER'} •{' '}
                    {item.source_language_code.toUpperCase()}
                  </Text>
                </View>
                <Text style={styles.partialText}>{item.original_text}</Text>
              </View>
            );
          })}
        </ScrollView>
      ) : null}

      <InCallLanguageModal
        visible={langModalVisible}
        initialSpoken={spokenLanguage}
        initialCaptionTarget={captionTargetLanguage}
        supportedCodes={config?.supported_languages}
        saving={updatingSettings}
        onClose={() => setLangModalVisible(false)}
        onSave={onUpdateLanguages}
      />

      <TranslatedAudioControlsModal
        visible={audioModalVisible}
        voiceConsentGranted={voiceConsentGranted}
        translatedAudioEnabled={translatedAudioEnabled}
        captionsEnabled={captionsEnabled}
        listeningMode={listeningMode}
        translatedAudioVolume={translatedAudioVolume}
        ttsReady={config?.tts_ready ?? false}
        lastTranslationLatencyMs={lastTranslationLatencyMs}
        lastTtsLatencyMs={lastTtsLatencyMs}
        saving={updatingSettings}
        onClose={() => setAudioModalVisible(false)}
        onToggleVoiceConsent={onSetVoiceConsent}
        onToggleTranslatedAudio={onToggleTranslatedAudio}
        onToggleCaptions={onToggleCaptions}
        onSelectListeningMode={onSelectListeningMode}
        onChangeVolume={onChangeVolume}
      />
    </View>
  );
}

function PipelineDebugPanel({
  debug,
  lastTranslationLatencyMs,
  lastTtsLatencyMs,
}: {
  debug: PipelineDebugState;
  lastTranslationLatencyMs: number | null;
  lastTtsLatencyMs: number | null;
}) {
  const rows: { label: string; ok: boolean; note?: string }[] = [
    { label: 'Microphone captured', ok: debug.micCaptured },
    { label: 'LiveKit worker joined', ok: debug.workerConnected },
    { label: 'LiveKit audio received', ok: debug.livekitAudioReceived },
    { label: 'ASR connected', ok: debug.asrConnected, note: debug.asrStatusLabel },
    { label: 'Transcript received', ok: debug.transcriptReceived },
    {
      label: 'Translation completed',
      ok: debug.translationCompleted,
      note:
        lastTranslationLatencyMs !== null
          ? `${lastTranslationLatencyMs}ms`
          : undefined,
    },
    {
      label: 'TTS generated',
      ok: debug.ttsGenerated,
      note: lastTtsLatencyMs !== null ? `${lastTtsLatencyMs}ms` : undefined,
    },
    { label: 'Translated audio published', ok: debug.translatedAudioPublished },
    {
      label: 'Translated audio subscribed',
      ok: debug.translatedAudioSubscribed,
    },
    { label: 'Translated audio received', ok: debug.translatedAudioReceived },
  ];

  return (
    <View style={styles.debugCard}>
      <Text style={styles.debugTitle}>PIPELINE DIAGNOSTICS</Text>
      <View style={styles.debugGrid}>
        {rows.map((row) => (
          <View key={row.label} style={styles.debugRow}>
            {row.ok ? (
              <CheckCircle2 size={12} color={Colors.success} />
            ) : (
              <XCircle size={12} color={Colors.textMuted} />
            )}
            <Text style={styles.debugLabel} numberOfLines={1}>
              {row.label}
              {row.note ? ` (${row.note})` : ''}
            </Text>
          </View>
        ))}
      </View>
      {debug.lastStageDetail ? (
        <Text style={styles.debugDetail} numberOfLines={2}>
          {debug.lastStageDetail}
        </Text>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrapper: {
    gap: Spacing.xs,
  },
  consentCard: {
    backgroundColor: 'rgba(17, 24, 39, 0.90)',
    borderWidth: 1,
    borderColor: Colors.borderStrong,
    borderRadius: Radii.lg,
    padding: Spacing.sm + 2,
    gap: Spacing.xs,
  },
  consentHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  consentTitle: {
    ...Typography.label,
    color: Colors.textPrimary,
  },
  consentBody: {
    ...Typography.caption,
    color: Colors.textSecondary,
    lineHeight: 17,
  },
  consentActions: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: Spacing.xs,
    marginTop: 2,
  },
  consentGrantBtn: {
    flex: 1,
    backgroundColor: Colors.brandPrimary,
    borderRadius: Radii.sm,
    paddingVertical: 8,
    alignItems: 'center',
  },
  consentGrantText: {
    ...Typography.caption,
    color: Colors.textOnBrand,
    fontWeight: '700',
  },
  langQuickBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    backgroundColor: Colors.surfaceElevated,
    borderWidth: 1,
    borderColor: Colors.border,
    borderRadius: Radii.sm,
    paddingHorizontal: Spacing.sm,
    paddingVertical: 8,
  },
  langQuickText: {
    ...Typography.caption,
    color: Colors.brandSecondary,
    fontWeight: '700',
  },
  activeBar: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    backgroundColor: 'rgba(17, 24, 39, 0.85)',
    borderWidth: 1,
    borderColor: Colors.border,
    borderRadius: Radii.md,
    paddingHorizontal: Spacing.sm,
    paddingVertical: 6,
    gap: Spacing.xs,
  },
  activeBarLeft: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    flex: 1,
  },
  liveDot: {
    width: 7,
    height: 7,
    borderRadius: 4,
    backgroundColor: Colors.brandTeal,
  },
  activeBarText: {
    fontSize: 11,
    fontWeight: '600',
    color: Colors.textSecondary,
    flexShrink: 1,
  },
  activeBarActions: {
    flexDirection: 'row',
    gap: 5,
  },
  miniBtn: {
    backgroundColor: Colors.infoSoft,
    borderRadius: Radii.xs,
    paddingHorizontal: 7,
    paddingVertical: 4,
  },
  voiceActiveBtn: {
    backgroundColor: 'rgba(20, 184, 166, 0.20)',
  },
  miniBtnText: {
    fontSize: 11,
    fontWeight: '700',
    color: Colors.brandSecondary,
  },
  revokeBtn: {
    backgroundColor: Colors.warningSoft,
  },
  revokeBtnText: {
    fontSize: 11,
    fontWeight: '700',
    color: Colors.warning,
  },
  errorBar: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    backgroundColor: Colors.dangerSoft,
    borderWidth: 1,
    borderColor: 'rgba(239, 68, 68, 0.35)',
    borderRadius: Radii.sm,
    paddingHorizontal: Spacing.sm,
    paddingVertical: 6,
  },
  warningText: {
    ...Typography.caption,
    color: Colors.warning,
    flex: 1,
  },
  errorText: {
    ...Typography.caption,
    color: '#FCA5A5',
    flex: 1,
  },
  progressRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: Spacing.xs,
  },
  progressText: {
    ...Typography.caption,
    color: Colors.brandSecondary,
  },
  feed: {
    maxHeight: 170,
  },
  feedContent: {
    gap: 6,
  },
  finalCard: {
    backgroundColor: 'rgba(9, 14, 26, 0.90)',
    borderWidth: 1,
    borderColor: Colors.borderStrong,
    borderRadius: Radii.md,
    padding: Spacing.sm,
    gap: 3,
  },
  speakingCard: {
    borderColor: Colors.brandTeal,
    backgroundColor: 'rgba(13, 47, 66, 0.92)',
  },
  partialCard: {
    backgroundColor: 'rgba(17, 24, 39, 0.72)',
    borderWidth: 1,
    borderStyle: 'dashed',
    borderColor: 'rgba(56, 189, 248, 0.40)',
    borderRadius: Radii.md,
    padding: Spacing.sm,
    gap: 3,
  },
  cardTop: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  badgeGroup: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  finalBadge: {
    fontSize: 10,
    fontWeight: '700',
    color: Colors.success,
    letterSpacing: 0.6,
  },
  speakingPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 3,
    backgroundColor: 'rgba(20, 184, 166, 0.22)',
    borderRadius: Radii.full,
    paddingHorizontal: 6,
    paddingVertical: 1,
  },
  speakingText: {
    fontSize: 9,
    fontWeight: '700',
    color: Colors.brandTeal,
  },
  partialBadge: {
    fontSize: 10,
    fontWeight: '700',
    color: Colors.brandSecondary,
    letterSpacing: 0.6,
  },
  pairLabel: {
    fontSize: 10,
    fontWeight: '600',
    color: Colors.textMuted,
  },
  translatedPrimary: {
    ...Typography.bodyMedium,
    fontWeight: '600',
    color: Colors.textPrimary,
  },
  originalSecondary: {
    ...Typography.caption,
    color: Colors.textSecondary,
  },
  partialText: {
    ...Typography.body,
    fontStyle: 'italic',
    color: Colors.textSecondary,
  },
  failedTag: {
    ...Typography.caption,
    color: Colors.danger,
  },
  debugBtnActive: {
    borderColor: Colors.brandTeal,
  },
  debugCard: {
    backgroundColor: 'rgba(9, 14, 26, 0.92)',
    borderWidth: 1,
    borderColor: Colors.borderStrong,
    borderRadius: Radii.md,
    padding: Spacing.xs + 2,
    gap: 5,
  },
  debugTitle: {
    fontSize: 10,
    fontWeight: '700',
    letterSpacing: 0.8,
    color: Colors.brandSecondary,
  },
  debugGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 6,
  },
  debugRow: {
    width: '48%',
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
  },
  debugLabel: {
    fontSize: 10,
    color: Colors.textSecondary,
    flex: 1,
  },
  debugDetail: {
    fontSize: 10,
    color: Colors.textMuted,
  },
});
