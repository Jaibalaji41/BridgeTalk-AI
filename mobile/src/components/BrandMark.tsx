import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';

import { Colors, Radii, Spacing, Typography } from '../constants/tokens';

interface BrandMarkProps {
  size?: 'sm' | 'md' | 'lg';
  showTagline?: boolean;
}

export function BrandMark({ size = 'md', showTagline = false }: BrandMarkProps) {
  const iconBoxSize = size === 'lg' ? 76 : size === 'sm' ? 38 : 52;
  const iconSize = size === 'lg' ? 36 : size === 'sm' ? 20 : 26;

  return (
    <View style={styles.wrapper}>
      <LinearGradient
        colors={Colors.gradientPrimary}
        start={{ x: 0, y: 0 }}
        end={{ x: 1, y: 1 }}
        style={[
          styles.iconBox,
          {
            width: iconBoxSize,
            height: iconBoxSize,
            borderRadius: size === 'lg' ? Radii.lg : Radii.sm,
          },
        ]}
      >
        <Ionicons name="globe-outline" size={iconSize} color={Colors.textOnBrand} />
        <View style={styles.pulseDot} />
      </LinearGradient>
      <View style={styles.textBlock}>
        <Text
          style={[
            styles.wordmark,
            size === 'lg' && styles.wordmarkLg,
            size === 'sm' && styles.wordmarkSm,
          ]}
        >
          BridgeTalk <Text style={styles.aiAccent}>AI</Text>
        </Text>
        {showTagline ? (
          <Text style={styles.tagline}>
            Speak your language. Understand the world.
          </Text>
        ) : null}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrapper: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: Spacing.sm,
  },
  iconBox: {
    alignItems: 'center',
    justifyContent: 'center',
    position: 'relative',
  },
  pulseDot: {
    position: 'absolute',
    bottom: 6,
    right: 6,
    width: 9,
    height: 9,
    borderRadius: 5,
    backgroundColor: Colors.brandTeal,
    borderWidth: 1.5,
    borderColor: Colors.background,
  },
  textBlock: {
    gap: 2,
  },
  wordmark: {
    ...Typography.title,
    color: Colors.textPrimary,
  },
  wordmarkLg: {
    ...Typography.display,
  },
  wordmarkSm: {
    ...Typography.heading,
  },
  aiAccent: {
    color: Colors.brandSecondary,
  },
  tagline: {
    ...Typography.caption,
    color: Colors.textSecondary,
  },
});
