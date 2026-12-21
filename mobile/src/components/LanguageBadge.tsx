import React from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { Colors, Radii, Spacing, Typography } from '../constants/tokens';
import { getLanguageMeta } from '../data/mockData';

interface LanguageBadgeProps {
  code?: string | null;
  showNative?: boolean;
  compact?: boolean;
}

export function LanguageBadge({
  code,
  showNative = true,
  compact = false,
}: LanguageBadgeProps) {
  const meta = getLanguageMeta(code);

  return (
    <View style={[styles.pill, compact && styles.compact]}>
      <Text style={styles.code}>{meta.code.toUpperCase()}</Text>
      {showNative ? (
        <Text style={styles.native} numberOfLines={1}>
          {meta.native_name}
        </Text>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  pill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    backgroundColor: Colors.infoSoft,
    borderWidth: 1,
    borderColor: 'rgba(56, 189, 248, 0.25)',
    borderRadius: Radii.full,
    paddingHorizontal: Spacing.xs + 2,
    paddingVertical: 3,
    alignSelf: 'flex-start',
  },
  compact: {
    paddingHorizontal: Spacing.xs,
    paddingVertical: 2,
  },
  code: {
    ...Typography.caption,
    fontWeight: '700',
    color: Colors.brandSecondary,
  },
  native: {
    ...Typography.caption,
    color: Colors.textPrimary,
  },
});
