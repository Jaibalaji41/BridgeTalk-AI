import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';

import { Colors, Radii, Spacing, Typography } from '../constants/tokens';
import { ContactItem } from '../types/domain';
import { Avatar } from './Avatar';
import { LanguageBadge } from './LanguageBadge';

interface ContactCardProps {
  contact: ContactItem;
  onPress: () => void;
  onVoiceCall: () => void;
  onVideoCall: () => void;
}

export function ContactCard({
  contact,
  onPress,
  onVoiceCall,
  onVideoCall,
}: ContactCardProps) {
  const displayName = contact.nickname || contact.contact_user.full_name;

  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`Open contact ${displayName}`}
      onPress={onPress}
      style={({ pressed }) => [styles.card, pressed && styles.pressed]}
    >
      <Avatar name={displayName} size={48} online={!contact.is_blocked} />

      <View style={styles.info}>
        <View style={styles.titleRow}>
          <Text style={styles.name} numberOfLines={1}>
            {displayName}
          </Text>
          {contact.is_favorite ? (
            <Ionicons name="star" size={14} color={Colors.warning} />
          ) : null}
        </View>

        <View style={styles.metaRow}>
          <LanguageBadge
            code={contact.contact_user.spoken_language_code}
            compact
          />
          <Text style={styles.status} numberOfLines={1}>
            {contact.contact_user.status_message || `@${contact.contact_user.username}`}
          </Text>
        </View>
      </View>

      <View style={styles.actions}>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={`Voice call ${displayName}`}
          onPress={onVoiceCall}
          style={styles.iconButton}
          hitSlop={6}
        >
          <Ionicons name="call-outline" size={18} color={Colors.brandSecondary} />
        </Pressable>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={`Video call ${displayName}`}
          onPress={onVideoCall}
          style={[styles.iconButton, styles.videoButton]}
          hitSlop={6}
        >
          <Ionicons name="videocam-outline" size={18} color={Colors.brandTeal} />
        </Pressable>
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  card: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
    borderRadius: Radii.md,
    padding: Spacing.sm + 2,
    gap: Spacing.sm,
  },
  pressed: {
    backgroundColor: Colors.surfaceElevated,
  },
  info: {
    flex: 1,
    gap: 5,
  },
  titleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  name: {
    ...Typography.bodyMedium,
    fontWeight: '600',
    color: Colors.textPrimary,
    flexShrink: 1,
  },
  metaRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  status: {
    ...Typography.caption,
    color: Colors.textSecondary,
    flex: 1,
  },
  actions: {
    flexDirection: 'row',
    gap: 6,
  },
  iconButton: {
    width: 36,
    height: 36,
    borderRadius: Radii.full,
    backgroundColor: Colors.infoSoft,
    alignItems: 'center',
    justifyContent: 'center',
  },
  videoButton: {
    backgroundColor: 'rgba(20, 184, 166, 0.16)',
  },
});
