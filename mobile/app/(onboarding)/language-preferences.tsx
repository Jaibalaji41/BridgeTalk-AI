import React, { useState } from 'react';
import {
  Pressable,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  View,
} from 'react-native';
import { useRouter } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';

import { Button } from '../../src/components/Button';
import { LanguageSelector } from '../../src/components/LanguageSelector';
import { ScreenContainer } from '../../src/components/ScreenContainer';
import { Colors, Radii, Spacing, Typography } from '../../src/constants/tokens';
import { useAuth } from '../../src/context/AuthContext';
import { SUPPORTED_LANGUAGES } from '../../src/data/mockData';
import { ApiError } from '../../src/services/api';
import { SupportedLanguageCode } from '../../src/types/domain';

type ActiveSection = 'spoken' | 'caption' | 'voice';

export default function LanguagePreferencesScreen() {
  const { user, updateLanguages, updateProfileSetup } = useAuth();
  const router = useRouter();

  const pref = user?.language_preference;
  const [spoken, setSpoken] = useState<SupportedLanguageCode>(
    pref?.spoken_language_code || 'en'
  );
  const [caption, setCaption] = useState<SupportedLanguageCode>(
    pref?.preferred_caption_language_code || 'en'
  );
  const [voiceOut, setVoiceOut] = useState<SupportedLanguageCode>(
    pref?.preferred_voice_output_language_code || 'en'
  );
  const [voiceGender, setVoiceGender] = useState<'neutral' | 'female' | 'male'>(
    pref?.voice_gender_preference || 'neutral'
  );
  const [autoPlayAudio, setAutoPlayAudio] = useState(
    pref?.auto_play_translated_audio ?? true
  );
  const [showOriginalCaptions, setShowOriginalCaptions] = useState(
    pref?.show_original_captions ?? true
  );
  const [activeTab, setActiveTab] = useState<ActiveSection>('spoken');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const isOnboarding = !user?.onboarding_completed;

  const activeValue =
    activeTab === 'spoken'
      ? spoken
      : activeTab === 'caption'
      ? caption
      : voiceOut;

  const handleSelectLanguage = (code: SupportedLanguageCode) => {
    if (activeTab === 'spoken') setSpoken(code);
    else if (activeTab === 'caption') setCaption(code);
    else setVoiceOut(code);
  };

  const handleSave = async () => {
    setError(null);
    setLoading(true);
    try {
      await updateLanguages({
        spoken_language_code: spoken,
        preferred_caption_language_code: caption,
        preferred_voice_output_language_code: voiceOut,
        voice_gender_preference: voiceGender,
        auto_play_translated_audio: autoPlayAudio,
        show_original_captions: showOriginalCaptions,
      });
      if (isOnboarding) {
        await updateProfileSetup({ onboarding_completed: true });
      }
      router.replace('/(tabs)');
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : 'Unable to save language settings.'
      );
    } finally {
      setLoading(false);
    }
  };

  const getLangName = (code: SupportedLanguageCode) =>
    SUPPORTED_LANGUAGES.find((l) => l.code === code)?.name || code.toUpperCase();

  return (
    <ScreenContainer edges={['top', 'bottom']}>
      <ScrollView
        contentContainerStyle={styles.content}
        showsVerticalScrollIndicator={false}
      >
        <View style={styles.header}>
          {!isOnboarding ? (
            <Pressable
              onPress={() => router.back()}
              style={styles.backRow}
              hitSlop={10}
            >
              <Ionicons
                name="arrow-back"
                size={20}
                color={Colors.textPrimary}
              />
              <Text style={styles.backText}>Back</Text>
            </Pressable>
          ) : (
            <Text style={styles.stepLabel}>STEP 2 OF 2</Text>
          )}
          <Text style={styles.title}>Language preferences</Text>
          <Text style={styles.subtitle}>
            Choose what you speak, how live captions appear, and your preferred
            translated voice language.
          </Text>
        </View>

        <View style={styles.segmentRow}>
          {(
            [
              { key: 'spoken', label: 'I Speak', value: getLangName(spoken) },
              { key: 'caption', label: 'Captions', value: getLangName(caption) },
              { key: 'voice', label: 'Voice Out', value: getLangName(voiceOut) },
            ] as const
          ).map((item) => {
            const active = activeTab === item.key;
            return (
              <Pressable
                key={item.key}
                onPress={() => setActiveTab(item.key)}
                style={[styles.segmentCard, active && styles.segmentCardActive]}
              >
                <Text style={styles.segmentLabel}>{item.label}</Text>
                <Text
                  style={[
                    styles.segmentValue,
                    active && styles.segmentValueActive,
                  ]}
                  numberOfLines={1}
                >
                  {item.value}
                </Text>
              </Pressable>
            );
          })}
        </View>

        <View style={styles.selectorBlock}>
          <Text style={styles.sectionHeading}>
            {activeTab === 'spoken'
              ? 'Select your primary spoken language'
              : activeTab === 'caption'
              ? 'Select your live caption target language'
              : 'Select translated voice playback language'}
          </Text>
          <LanguageSelector
            selectedCode={activeValue}
            onSelect={handleSelectLanguage}
          />
        </View>

        <View style={styles.card}>
          <Text style={styles.sectionHeading}>Translated Voice Profile</Text>
          <View style={styles.genderRow}>
            {(['neutral', 'female', 'male'] as const).map((option) => {
              const selected = voiceGender === option;
              return (
                <Pressable
                  key={option}
                  onPress={() => setVoiceGender(option)}
                  style={[styles.chip, selected && styles.chipSelected]}
                >
                  <Text
                    style={[
                      styles.chipText,
                      selected && styles.chipTextSelected,
                    ]}
                  >
                    {option.charAt(0).toUpperCase() + option.slice(1)}
                  </Text>
                </Pressable>
              );
            })}
          </View>

          <View style={styles.toggleRow}>
            <View style={styles.toggleCopy}>
              <Text style={styles.toggleTitle}>Auto-play translated audio</Text>
              <Text style={styles.toggleDesc}>
                Hear translated speech automatically during voice and video calls
              </Text>
            </View>
            <Switch
              value={autoPlayAudio}
              onValueChange={setAutoPlayAudio}
              trackColor={{ false: Colors.surfaceSubtle, true: Colors.brandPrimary }}
              thumbColor={Colors.textOnBrand}
            />
          </View>

          <View style={styles.toggleRow}>
            <View style={styles.toggleCopy}>
              <Text style={styles.toggleTitle}>Show original transcript</Text>
              <Text style={styles.toggleDesc}>
                Display speaker’s original script alongside translated captions
              </Text>
            </View>
            <Switch
              value={showOriginalCaptions}
              onValueChange={setShowOriginalCaptions}
              trackColor={{ false: Colors.surfaceSubtle, true: Colors.brandPrimary }}
              thumbColor={Colors.textOnBrand}
            />
          </View>
        </View>

        {error ? <Text style={styles.errorText}>{error}</Text> : null}

        <Button
          label={isOnboarding ? 'Finish Setup' : 'Save Preferences'}
          onPress={handleSave}
          loading={loading}
        />
      </ScrollView>
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  content: {
    flexGrow: 1,
    paddingHorizontal: Spacing.lg,
    paddingVertical: Spacing.xl,
    gap: Spacing.lg,
  },
  header: {
    gap: Spacing.xxs + 2,
  },
  backRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    marginBottom: Spacing.xs,
  },
  backText: {
    ...Typography.bodyMedium,
    color: Colors.textPrimary,
  },
  stepLabel: {
    ...Typography.caption,
    color: Colors.brandTeal,
    fontWeight: '700',
    letterSpacing: 1,
  },
  title: {
    ...Typography.display,
    color: Colors.textPrimary,
  },
  subtitle: {
    ...Typography.body,
    color: Colors.textSecondary,
  },
  segmentRow: {
    flexDirection: 'row',
    gap: Spacing.xs,
  },
  segmentCard: {
    flex: 1,
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
    borderRadius: Radii.md,
    padding: Spacing.sm,
    gap: 2,
  },
  segmentCardActive: {
    backgroundColor: 'rgba(37, 99, 235, 0.16)',
    borderColor: Colors.brandSecondary,
  },
  segmentLabel: {
    ...Typography.caption,
    color: Colors.textMuted,
    fontWeight: '600',
  },
  segmentValue: {
    ...Typography.bodyMedium,
    fontWeight: '600',
    color: Colors.textPrimary,
  },
  segmentValueActive: {
    color: Colors.brandSecondary,
  },
  selectorBlock: {
    gap: Spacing.sm,
  },
  sectionHeading: {
    ...Typography.label,
    color: Colors.textSecondary,
  },
  card: {
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
    borderRadius: Radii.lg,
    padding: Spacing.md,
    gap: Spacing.md,
  },
  genderRow: {
    flexDirection: 'row',
    gap: Spacing.xs,
  },
  chip: {
    flex: 1,
    alignItems: 'center',
    paddingVertical: Spacing.xs + 2,
    borderRadius: Radii.sm,
    backgroundColor: Colors.surfaceElevated,
    borderWidth: 1,
    borderColor: Colors.border,
  },
  chipSelected: {
    backgroundColor: Colors.infoSoft,
    borderColor: Colors.brandSecondary,
  },
  chipText: {
    ...Typography.label,
    color: Colors.textSecondary,
  },
  chipTextSelected: {
    color: Colors.brandSecondary,
  },
  toggleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: Spacing.md,
  },
  toggleCopy: {
    flex: 1,
    gap: 2,
  },
  toggleTitle: {
    ...Typography.bodyMedium,
    color: Colors.textPrimary,
  },
  toggleDesc: {
    ...Typography.caption,
    color: Colors.textMuted,
  },
  errorText: {
    ...Typography.caption,
    color: Colors.danger,
  },
});
