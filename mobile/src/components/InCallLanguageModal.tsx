import React, { useEffect, useState } from 'react';
import { Modal, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';

import { Colors, Radii, Spacing, Typography } from '../constants/tokens';
import { SUPPORTED_LANGUAGES } from '../data/mockData';
import { SupportedLanguageCode } from '../types/domain';
import { Button } from './Button';
import { LanguageSelector } from './LanguageSelector';

interface InCallLanguageModalProps {
  visible: boolean;
  initialSpoken: SupportedLanguageCode;
  initialCaptionTarget: SupportedLanguageCode;
  supportedCodes?: SupportedLanguageCode[];
  saving: boolean;
  onClose: () => void;
  onSave: (spoken: SupportedLanguageCode, captionTarget: SupportedLanguageCode) => Promise<void>;
}

export function InCallLanguageModal({
  visible,
  initialSpoken,
  initialCaptionTarget,
  supportedCodes,
  saving,
  onClose,
  onSave,
}: InCallLanguageModalProps) {
  const [tab, setTab] = useState<'spoken' | 'caption'>('spoken');
  const [spoken, setSpoken] = useState<SupportedLanguageCode>(initialSpoken);
  const [captionTarget, setCaptionTarget] =
    useState<SupportedLanguageCode>(initialCaptionTarget);

  useEffect(() => {
    if (visible) {
      setSpoken(initialSpoken);
      setCaptionTarget(initialCaptionTarget);
    }
  }, [initialCaptionTarget, initialSpoken, visible]);

  const availableLanguages = supportedCodes?.length
    ? SUPPORTED_LANGUAGES.filter((l) => supportedCodes.includes(l.code))
    : SUPPORTED_LANGUAGES;

  const getLabel = (code: SupportedLanguageCode) =>
    SUPPORTED_LANGUAGES.find((l) => l.code === code)?.name || code.toUpperCase();

  return (
    <Modal visible={visible} animationType="slide" transparent>
      <View style={styles.backdrop}>
        <View style={styles.sheet}>
          <View style={styles.header}>
            <Text style={styles.title}>In-Call Translation Languages</Text>
            <Pressable onPress={onClose} hitSlop={10}>
              <Ionicons name="close" size={22} color={Colors.textSecondary} />
            </Pressable>
          </View>

          <Text style={styles.subtitle}>
            Changes apply safely without interrupting your LiveKit audio or video
            connection.
          </Text>

          <View style={styles.tabs}>
            <Pressable
              onPress={() => setTab('spoken')}
              style={[styles.tabCard, tab === 'spoken' && styles.tabActive]}
            >
              <Text style={styles.tabLabel}>I Speak</Text>
              <Text style={styles.tabValue}>{getLabel(spoken)}</Text>
            </Pressable>
            <Pressable
              onPress={() => setTab('caption')}
              style={[styles.tabCard, tab === 'caption' && styles.tabActive]}
            >
              <Text style={styles.tabLabel}>Captions I Read</Text>
              <Text style={styles.tabValue}>{getLabel(captionTarget)}</Text>
            </Pressable>
          </View>

          <ScrollView style={styles.scroll} showsVerticalScrollIndicator={false}>
            <LanguageSelector
              languages={availableLanguages}
              selectedCode={tab === 'spoken' ? spoken : captionTarget}
              onSelect={(code) => {
                if (tab === 'spoken') setSpoken(code);
                else setCaptionTarget(code);
              }}
            />
          </ScrollView>

          <Button
            label="Apply Live Languages"
            loading={saving}
            onPress={async () => {
              await onSave(spoken, captionTarget);
              onClose();
            }}
          />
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
    maxHeight: '85%',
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
  subtitle: {
    ...Typography.caption,
    color: Colors.textSecondary,
  },
  tabs: {
    flexDirection: 'row',
    gap: Spacing.sm,
  },
  tabCard: {
    flex: 1,
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
    borderRadius: Radii.md,
    padding: Spacing.sm,
    gap: 2,
  },
  tabActive: {
    backgroundColor: Colors.infoSoft,
    borderColor: Colors.brandSecondary,
  },
  tabLabel: {
    ...Typography.caption,
    color: Colors.textMuted,
  },
  tabValue: {
    ...Typography.bodyMedium,
    fontWeight: '600',
    color: Colors.textPrimary,
  },
  scroll: {
    maxHeight: 340,
  },
});
