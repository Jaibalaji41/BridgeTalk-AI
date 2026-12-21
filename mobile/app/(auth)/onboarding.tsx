import React, { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useRouter } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';

import { BrandMark } from '../../src/components/BrandMark';
import { Button } from '../../src/components/Button';
import { ScreenContainer } from '../../src/components/ScreenContainer';
import { Colors, Radii, Spacing, Typography } from '../../src/constants/tokens';
import { useAuth } from '../../src/context/AuthContext';
import { ONBOARDING_SLIDES } from '../../src/data/mockData';

export default function OnboardingScreen() {
  const [activeIndex, setActiveIndex] = useState(0);
  const router = useRouter();
  const { completeIntroOnboarding, enterPreviewMode } = useAuth();

  const slide = ONBOARDING_SLIDES[activeIndex];
  const isLast = activeIndex === ONBOARDING_SLIDES.length - 1;

  const handleNext = () => {
    if (!isLast) {
      setActiveIndex((prev) => prev + 1);
      return;
    }
    completeIntroOnboarding();
    router.replace('/(auth)/register');
  };

  const handleSkipToLogin = () => {
    completeIntroOnboarding();
    router.replace('/(auth)/login');
  };

  return (
    <ScreenContainer
      edges={['top', 'bottom']}
      gradientColors={Colors.gradientHero}
    >
      <ScrollView
        contentContainerStyle={styles.scrollContent}
        showsVerticalScrollIndicator={false}
      >
        <View style={styles.headerRow}>
          <BrandMark size="sm" />
          <Pressable onPress={handleSkipToLogin} hitSlop={10}>
            <Text style={styles.skipText}>Sign in</Text>
          </Pressable>
        </View>

        <View style={styles.heroCard}>
          <LinearGradient
            colors={Colors.gradientAccentSoft}
            style={styles.previewCard}
            start={{ x: 0, y: 0 }}
            end={{ x: 1, y: 1 }}
          >
            <View style={styles.pairPill}>
              <Ionicons
                name="sparkles-outline"
                size={14}
                color={Colors.brandSecondary}
              />
              <Text style={styles.pairText}>{slide.accentPair}</Text>
            </View>

            <View style={styles.bubbleSource}>
              <Text style={styles.bubbleLabel}>Spoken Audio</Text>
              <Text style={styles.bubbleText}>{slide.sampleSource}</Text>
            </View>

            <View style={styles.bubbleTranslated}>
              <Text style={styles.bubbleLabelAccent}>Live Translated Caption</Text>
              <Text style={styles.bubbleText}>{slide.sampleTranslated}</Text>
            </View>
          </LinearGradient>
        </View>

        <View style={styles.copyBlock}>
          <Text style={styles.eyebrow}>{slide.eyebrow}</Text>
          <Text style={styles.title}>{slide.title}</Text>
          <Text style={styles.description}>{slide.description}</Text>
        </View>

        <View style={styles.dotsRow}>
          {ONBOARDING_SLIDES.map((item, idx) => (
            <Pressable
              key={item.id}
              onPress={() => setActiveIndex(idx)}
              style={[styles.dot, idx === activeIndex && styles.dotActive]}
            />
          ))}
        </View>

        <View style={styles.actions}>
          <Button
            label={isLast ? 'Create Account' : 'Continue'}
            onPress={handleNext}
          />
          {__DEV__ || process.env.EXPO_PUBLIC_ENABLE_DEMO_PREVIEW === 'true' ? (
            <Button
              label="Explore Dev Sample Workspace"
              variant="secondary"
              onPress={() => {
                enterPreviewMode();
                router.replace('/(tabs)');
              }}
            />
          ) : (
            <Button
              label="Sign In to Existing Account"
              variant="secondary"
              onPress={handleSkipToLogin}
            />
          )}
        </View>
      </ScrollView>
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  scrollContent: {
    flexGrow: 1,
    paddingHorizontal: Spacing.lg,
    paddingVertical: Spacing.md,
    justifyContent: 'space-between',
    gap: Spacing.lg,
  },
  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  skipText: {
    ...Typography.bodyMedium,
    color: Colors.brandSecondary,
    fontWeight: '600',
  },
  heroCard: {
    marginTop: Spacing.sm,
  },
  previewCard: {
    borderRadius: Radii.xl,
    borderWidth: 1,
    borderColor: Colors.borderStrong,
    padding: Spacing.lg,
    gap: Spacing.md,
  },
  pairPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    alignSelf: 'flex-start',
    backgroundColor: Colors.surfaceGlass,
    borderRadius: Radii.full,
    paddingHorizontal: Spacing.sm,
    paddingVertical: 5,
  },
  pairText: {
    ...Typography.caption,
    color: Colors.brandSecondary,
    fontWeight: '700',
  },
  bubbleSource: {
    backgroundColor: Colors.surface,
    borderRadius: Radii.md,
    padding: Spacing.md,
    borderWidth: 1,
    borderColor: Colors.border,
    gap: 4,
  },
  bubbleTranslated: {
    backgroundColor: 'rgba(14, 165, 233, 0.14)',
    borderRadius: Radii.md,
    padding: Spacing.md,
    borderWidth: 1,
    borderColor: 'rgba(56, 189, 248, 0.35)',
    gap: 4,
  },
  bubbleLabel: {
    ...Typography.caption,
    color: Colors.textMuted,
    fontWeight: '600',
  },
  bubbleLabelAccent: {
    ...Typography.caption,
    color: Colors.brandSecondary,
    fontWeight: '600',
  },
  bubbleText: {
    ...Typography.heading,
    color: Colors.textPrimary,
  },
  copyBlock: {
    gap: Spacing.xs,
  },
  eyebrow: {
    ...Typography.caption,
    color: Colors.brandTeal,
    fontWeight: '700',
    letterSpacing: 1,
  },
  title: {
    ...Typography.display,
    color: Colors.textPrimary,
  },
  description: {
    ...Typography.body,
    color: Colors.textSecondary,
  },
  dotsRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  dot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    backgroundColor: Colors.surfaceSubtle,
  },
  dotActive: {
    width: 26,
    backgroundColor: Colors.brandSecondary,
  },
  actions: {
    gap: Spacing.sm,
    paddingBottom: Spacing.sm,
  },
});
