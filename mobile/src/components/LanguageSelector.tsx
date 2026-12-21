import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';

import { Colors, Radii, Spacing, Typography } from '../constants/tokens';
import { SUPPORTED_LANGUAGES } from '../data/mockData';
import { LanguageItem, SupportedLanguageCode } from '../types/domain';

interface LanguageSelectorProps {
  selectedCode: SupportedLanguageCode;
  onSelect: (code: SupportedLanguageCode) => void;
  languages?: LanguageItem[];
}

export function LanguageSelector({
  selectedCode,
  onSelect,
  languages = SUPPORTED_LANGUAGES,
}: LanguageSelectorProps) {
  return (
    <View style={styles.grid}>
      {languages.map((lang) => {
        const selected = lang.code === selectedCode;
        return (
          <Pressable
            key={lang.code}
            accessibilityRole="radio"
            accessibilityState={{ selected }}
            accessibilityLabel={`${lang.name} (${lang.native_name})`}
            onPress={() => onSelect(lang.code)}
            style={({ pressed }) => [
              styles.card,
              selected && styles.cardSelected,
              pressed && styles.pressed,
            ]}
          >
            <View style={styles.cardTop}>
              <Text style={styles.codeTag}>{lang.code.toUpperCase()}</Text>
              {selected ? (
                <Ionicons
                  name="checkmark-circle"
                  size={20}
                  color={Colors.brandSecondary}
                />
              ) : (
                <View style={styles.radioEmpty} />
              )}
            </View>
            <Text style={styles.nativeName}>{lang.native_name}</Text>
            <Text style={styles.englishName}>{lang.name}</Text>
            {lang.region_hint ? (
              <Text style={styles.regionHint} numberOfLines={1}>
                {lang.region_hint}
              </Text>
            ) : null}
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  grid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: Spacing.sm,
  },
  card: {
    width: '48%',
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
    borderRadius: Radii.md,
    padding: Spacing.md,
    gap: 4,
  },
  cardSelected: {
    backgroundColor: 'rgba(37, 99, 235, 0.14)',
    borderColor: Colors.brandSecondary,
  },
  pressed: {
    opacity: 0.85,
  },
  cardTop: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 4,
  },
  codeTag: {
    ...Typography.caption,
    fontWeight: '700',
    color: Colors.brandSecondary,
  },
  radioEmpty: {
    width: 18,
    height: 18,
    borderRadius: 9,
    borderWidth: 1.5,
    borderColor: Colors.borderStrong,
  },
  nativeName: {
    ...Typography.heading,
    color: Colors.textPrimary,
  },
  englishName: {
    ...Typography.bodyMedium,
    color: Colors.textSecondary,
  },
  regionHint: {
    ...Typography.caption,
    color: Colors.textMuted,
  },
});
