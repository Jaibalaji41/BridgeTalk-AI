import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';

import { Colors, Radii, Spacing, Typography } from '../constants/tokens';

interface IntegrationBannerProps {
  title: string;
  description: string;
  tone?: 'info' | 'warning';
}

export function IntegrationBanner({
  title,
  description,
  tone = 'warning',
}: IntegrationBannerProps) {
  const isWarning = tone === 'warning';

  return (
    <View
      style={[
        styles.banner,
        isWarning ? styles.warningBanner : styles.infoBanner,
      ]}
    >
      <Ionicons
        name={isWarning ? 'construct-outline' : 'information-circle-outline'}
        size={18}
        color={isWarning ? Colors.warning : Colors.info}
      />
      <View style={styles.textWrap}>
        <Text
          style={[
            styles.title,
            { color: isWarning ? Colors.warning : Colors.info },
          ]}
        >
          {title}
        </Text>
        <Text style={styles.description}>{description}</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  banner: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: Spacing.xs + 2,
    borderRadius: Radii.md,
    padding: Spacing.sm + 2,
    borderWidth: 1,
  },
  warningBanner: {
    backgroundColor: Colors.warningSoft,
    borderColor: 'rgba(245, 158, 11, 0.30)',
  },
  infoBanner: {
    backgroundColor: Colors.infoSoft,
    borderColor: 'rgba(56, 189, 248, 0.30)',
  },
  textWrap: {
    flex: 1,
    gap: 2,
  },
  title: {
    ...Typography.label,
  },
  description: {
    ...Typography.caption,
    color: Colors.textSecondary,
    lineHeight: 17,
  },
});
