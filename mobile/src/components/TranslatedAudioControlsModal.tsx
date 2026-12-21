import React from 'react';
import { Modal, Pressable, StyleSheet, Switch, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';

import { Colors, Radii, Spacing, Typography } from '../constants/tokens';
import { ListeningMode } from '../types/domain';
import { Button } from './Button';

interface TranslatedAudioControlsModalProps {
  visible: boolean;
  voiceConsentGranted: boolean;
  translatedAudioEnabled: boolean;
  captionsEnabled: boolean;
  listeningMode: ListeningMode;
  translatedAudioVolume: number;
  ttsReady: boolean;
  lastTranslationLatencyMs: number | null;
  lastTtsLatencyMs: number | null;
  saving: boolean;
  onClose: () => void;
  onToggleVoiceConsent: (granted: boolean) => Promise<void>;
  onToggleTranslatedAudio: () => Promise<void>;
  onToggleCaptions: () => Promise<void>;
  onSelectListeningMode: (mode: ListeningMode) => Promise<void>;
  onChangeVolume: (volume: number) => Promise<void>;
}

const VOLUME_PRESETS = [0.5, 0.75, 1.0, 1.25];

export function TranslatedAudioControlsModal({
  visible,
  voiceConsentGranted,
  translatedAudioEnabled,
  captionsEnabled,
  listeningMode,
  translatedAudioVolume,
  ttsReady,
  lastTranslationLatencyMs,
  lastTtsLatencyMs,
  saving,
  onClose,
  onToggleVoiceConsent,
  onToggleTranslatedAudio,
  onToggleCaptions,
  onSelectListeningMode,
  onChangeVolume,
}: TranslatedAudioControlsModalProps) {
  return (
    <Modal visible={visible} animationType="slide" transparent>
      <View style={styles.backdrop}>
        <View style={styles.sheet}>
          <View style={styles.header}>
            <Text style={styles.title}>Translated Audio & Mix Controls</Text>
            <Pressable onPress={onClose} hitSlop={10}>
              <Ionicons name="close" size={22} color={Colors.textSecondary} />
            </Pressable>
          </View>

          <View style={styles.noticeBox}>
            <Ionicons
              name="shield-checkmark-outline"
              size={16}
              color={Colors.brandTeal}
            />
            <Text style={styles.noticeText}>
              Synthesized translated speech uses a distinct studio voice and
              never imitates or clones the caller’s voice.
            </Text>
          </View>

          {!ttsReady ? (
            <View style={styles.warnBox}>
              <Text style={styles.warnText}>
                Backend TTS provider key (SARVAM_API_KEY) is not configured.
              </Text>
            </View>
          ) : null}

          <View style={styles.card}>
            <View style={styles.row}>
              <View style={styles.rowCopy}>
                <Text style={styles.rowTitle}>Voice Synthesis Consent</Text>
                <Text style={styles.rowDesc}>
                  Allow streaming synthesis of finalized translations
                </Text>
              </View>
              <Switch
                disabled={saving}
                value={voiceConsentGranted}
                onValueChange={(v) => onToggleVoiceConsent(v)}
                trackColor={{
                  false: Colors.surfaceSubtle,
                  true: Colors.brandPrimary,
                }}
                thumbColor={Colors.textOnBrand}
              />
            </View>

            <View style={styles.row}>
              <View style={styles.rowCopy}>
                <Text style={styles.rowTitle}>Translated Voice Audio</Text>
                <Text style={styles.rowDesc}>
                  Enable synthesized audio independently of captions
                </Text>
              </View>
              <Switch
                disabled={saving || !voiceConsentGranted}
                value={translatedAudioEnabled}
                onValueChange={() => onToggleTranslatedAudio()}
                trackColor={{
                  false: Colors.surfaceSubtle,
                  true: Colors.brandTeal,
                }}
                thumbColor={Colors.textOnBrand}
              />
            </View>

            <View style={styles.row}>
              <View style={styles.rowCopy}>
                <Text style={styles.rowTitle}>Live Translated Captions</Text>
                <Text style={styles.rowDesc}>
                  Show synchronized original & translated text
                </Text>
              </View>
              <Switch
                disabled={saving}
                value={captionsEnabled}
                onValueChange={() => onToggleCaptions()}
                trackColor={{
                  false: Colors.surfaceSubtle,
                  true: Colors.brandPrimary,
                }}
                thumbColor={Colors.textOnBrand}
              />
            </View>
          </View>

          <View style={styles.section}>
            <Text style={styles.sectionTitle}>Listening Channel Preference</Text>
            <View style={styles.modeRow}>
              {(
                [
                  { id: 'original', label: 'Original Only' },
                  { id: 'translated', label: 'Translated Only' },
                  { id: 'both', label: 'Both (Ducked)' },
                ] as const
              ).map((opt) => {
                const active = listeningMode === opt.id;
                return (
                  <Pressable
                    key={opt.id}
                    disabled={saving}
                    onPress={() => onSelectListeningMode(opt.id)}
                    style={[styles.modeBtn, active && styles.modeBtnActive]}
                  >
                    <Text
                      style={[
                        styles.modeBtnText,
                        active && styles.modeBtnTextActive,
                      ]}
                    >
                      {opt.label}
                    </Text>
                  </Pressable>
                );
              })}
            </View>
          </View>

          <View style={styles.section}>
            <View style={styles.volHeader}>
              <Text style={styles.sectionTitle}>Translated Voice Volume</Text>
              <Text style={styles.volValue}>
                {Math.round(translatedAudioVolume * 100)}%
              </Text>
            </View>
            <View style={styles.volRow}>
              <Pressable
                onPress={() =>
                  onChangeVolume(
                    Math.max(0, Number((translatedAudioVolume - 0.15).toFixed(2)))
                  )
                }
                style={styles.volStepBtn}
              >
                <Ionicons name="remove" size={18} color={Colors.textPrimary} />
              </Pressable>

              {VOLUME_PRESETS.map((preset) => {
                const active = Math.abs(translatedAudioVolume - preset) < 0.06;
                return (
                  <Pressable
                    key={preset}
                    onPress={() => onChangeVolume(preset)}
                    style={[styles.volPill, active && styles.volPillActive]}
                  >
                    <Text
                      style={[
                        styles.volPillText,
                        active && styles.volPillTextActive,
                      ]}
                    >
                      {Math.round(preset * 100)}%
                    </Text>
                  </Pressable>
                );
              })}

              <Pressable
                onPress={() =>
                  onChangeVolume(
                    Math.min(1.5, Number((translatedAudioVolume + 0.15).toFixed(2)))
                  )
                }
                style={styles.volStepBtn}
              >
                <Ionicons name="add" size={18} color={Colors.textPrimary} />
              </Pressable>
            </View>
          </View>

          {lastTranslationLatencyMs !== null || lastTtsLatencyMs !== null ? (
            <Text style={styles.latencyLine}>
              Measured Pipeline Latency:{' '}
              {lastTranslationLatencyMs !== null
                ? `MT ${lastTranslationLatencyMs}ms`
                : 'MT --'}{' '}
              •{' '}
              {lastTtsLatencyMs !== null
                ? `TTS First Byte ${lastTtsLatencyMs}ms`
                : 'TTS --'}
            </Text>
          ) : null}

          <Button label="Done" onPress={onClose} />
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdrop: {
    flex: 1,
    backgroundColor: 'rgba(0, 0, 0, 0.72)',
    justifyContent: 'flex-end',
  },
  sheet: {
    backgroundColor: Colors.background,
    borderTopLeftRadius: Radii.xl,
    borderTopRightRadius: Radii.xl,
    borderTopWidth: 1,
    borderColor: Colors.borderStrong,
    padding: Spacing.lg,
    gap: Spacing.md,
  },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  title: {
    ...Typography.heading,
    color: Colors.textPrimary,
  },
  noticeBox: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 8,
    backgroundColor: 'rgba(20, 184, 166, 0.12)',
    borderWidth: 1,
    borderColor: 'rgba(20, 184, 166, 0.3)',
    borderRadius: Radii.md,
    padding: Spacing.sm,
  },
  noticeText: {
    ...Typography.caption,
    color: Colors.textSecondary,
    flex: 1,
    lineHeight: 17,
  },
  warnBox: {
    backgroundColor: Colors.warningSoft,
    borderRadius: Radii.sm,
    padding: Spacing.sm,
  },
  warnText: {
    ...Typography.caption,
    color: Colors.warning,
  },
  card: {
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
    borderRadius: Radii.lg,
    padding: Spacing.md,
    gap: Spacing.sm,
  },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: Spacing.md,
  },
  rowCopy: {
    flex: 1,
    gap: 2,
  },
  rowTitle: {
    ...Typography.bodyMedium,
    color: Colors.textPrimary,
  },
  rowDesc: {
    ...Typography.caption,
    color: Colors.textMuted,
  },
  section: {
    gap: Spacing.xs,
  },
  sectionTitle: {
    ...Typography.label,
    color: Colors.textSecondary,
  },
  modeRow: {
    flexDirection: 'row',
    gap: Spacing.xs,
  },
  modeBtn: {
    flex: 1,
    alignItems: 'center',
    paddingVertical: 10,
    borderRadius: Radii.sm,
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
  },
  modeBtnActive: {
    backgroundColor: Colors.infoSoft,
    borderColor: Colors.brandSecondary,
  },
  modeBtnText: {
    fontSize: 12,
    fontWeight: '600',
    color: Colors.textSecondary,
  },
  modeBtnTextActive: {
    color: Colors.brandSecondary,
  },
  volHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  volValue: {
    ...Typography.label,
    color: Colors.brandSecondary,
  },
  volRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 6,
  },
  volStepBtn: {
    width: 38,
    height: 38,
    borderRadius: Radii.sm,
    backgroundColor: Colors.surfaceElevated,
    borderWidth: 1,
    borderColor: Colors.border,
    alignItems: 'center',
    justifyContent: 'center',
  },
  volPill: {
    flex: 1,
    alignItems: 'center',
    paddingVertical: 9,
    borderRadius: Radii.sm,
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
  },
  volPillActive: {
    backgroundColor: Colors.infoSoft,
    borderColor: Colors.brandSecondary,
  },
  volPillText: {
    ...Typography.caption,
    color: Colors.textSecondary,
    fontWeight: '600',
  },
  volPillTextActive: {
    color: Colors.brandSecondary,
  },
  latencyLine: {
    ...Typography.caption,
    color: Colors.textMuted,
    textAlign: 'center',
  },
});
