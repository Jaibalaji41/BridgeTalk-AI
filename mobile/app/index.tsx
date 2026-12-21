import React from 'react';
import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';

import { BrandMark } from '../src/components/BrandMark';
import { ScreenContainer } from '../src/components/ScreenContainer';
import { Colors, Spacing, Typography } from '../src/constants/tokens';

export default function SplashScreen() {
  return (
    <ScreenContainer
      edges={['top', 'bottom']}
      gradientColors={Colors.gradientHero}
      style={styles.container}
    >
      <View style={styles.center}>
        <BrandMark size="lg" showTagline />
        <Text style={styles.subtitle}>
          Speak freely across English, Tamil, Hindi, Telugu, Malayalam & Kannada.
        </Text>
      </View>

      <View style={styles.footer}>
        <ActivityIndicator color={Colors.brandSecondary} size="small" />
        <Text style={styles.loadingText}>Initializing BridgeTalk workspace...</Text>
      </View>
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  container: {
    justifyContent: 'space-between',
    paddingHorizontal: Spacing.xl,
    paddingVertical: Spacing.xxl,
  },
  center: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    gap: Spacing.lg,
  },
  subtitle: {
    ...Typography.body,
    color: Colors.textSecondary,
    textAlign: 'center',
    maxWidth: 300,
  },
  footer: {
    alignItems: 'center',
    gap: Spacing.xs,
  },
  loadingText: {
    ...Typography.caption,
    color: Colors.textMuted,
  },
});
