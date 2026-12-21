import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';

import { Colors, Typography } from '../constants/tokens';

interface AvatarProps {
  name: string;
  size?: number;
  online?: boolean;
}

const PALETTE: readonly [string, string][] = [
  ['#2563EB', '#0EA5E9'],
  ['#0D9488', '#14B8A6'],
  ['#4F46E5', '#6366F1'],
  ['#0284C7', '#38BDF8'],
];

function getInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return 'BT';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export function Avatar({ name, size = 48, online = false }: AvatarProps) {
  const charSum = name.split('').reduce((acc, ch) => acc + ch.charCodeAt(0), 0);
  const colors = PALETTE[charSum % PALETTE.length];

  return (
    <View style={{ width: size, height: size }}>
      <LinearGradient
        colors={colors}
        start={{ x: 0, y: 0 }}
        end={{ x: 1, y: 1 }}
        style={[
          styles.circle,
          { width: size, height: size, borderRadius: size / 2 },
        ]}
      >
        <Text style={[styles.initials, { fontSize: Math.max(13, size * 0.36) }]}>
          {getInitials(name)}
        </Text>
      </LinearGradient>
      {online ? (
        <View
          style={[
            styles.onlineDot,
            {
              width: Math.max(10, size * 0.24),
              height: Math.max(10, size * 0.24),
              borderRadius: Math.max(5, size * 0.12),
            },
          ]}
        />
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  circle: {
    alignItems: 'center',
    justifyContent: 'center',
  },
  initials: {
    ...Typography.heading,
    color: Colors.textOnBrand,
    fontWeight: '700',
  },
  onlineDot: {
    position: 'absolute',
    bottom: 0,
    right: 0,
    backgroundColor: Colors.success,
    borderWidth: 2,
    borderColor: Colors.background,
  },
});
