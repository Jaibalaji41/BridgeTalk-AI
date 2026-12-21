import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';

import { Colors, Radii, Spacing, Typography } from '../constants/tokens';
import { CallSessionItem } from '../types/domain';
import { Avatar } from './Avatar';

interface CallHistoryCardProps {
  call: CallSessionItem;
  currentUserId: string;
  onRedial: () => void;
}

function formatDuration(seconds: number, status: string): string {
  if (status === 'missed') return 'Missed';
  if (status === 'declined') return 'Declined';
  if (status === 'cancelled') return 'Cancelled';
  if (!seconds) return '0m 00s';
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${mins}m ${secs.toString().padStart(2, '0')}s`;
}

function formatTimestamp(iso: string): string {
  const date = new Date(iso);
  return date.toLocaleDateString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function CallHistoryCard({
  call,
  currentUserId,
  onRedial,
}: CallHistoryCardProps) {
  const isOutgoing = call.caller_id === currentUserId;
  const peer = isOutgoing ? call.callee : call.caller;
  const isMissed =
    call.status === 'missed' ||
    call.status === 'declined' ||
    call.status === 'cancelled';

  return (
    <View style={styles.card}>
      <Avatar name={peer.full_name} size={46} />

      <View style={styles.body}>
        <View style={styles.topRow}>
          <Text style={styles.name} numberOfLines={1}>
            {peer.full_name}
          </Text>
          <Text style={styles.time}>{formatTimestamp(call.created_at)}</Text>
        </View>

        <View style={styles.subRow}>
          <Ionicons
            name={
              isMissed
                ? 'arrow-down-outline'
                : isOutgoing
                ? 'arrow-up-outline'
                : 'arrow-down-outline'
            }
            size={14}
            color={isMissed ? Colors.danger : Colors.success}
          />
          <Text style={[styles.statusText, isMissed && styles.missedText]}>
            {isOutgoing ? 'Outgoing' : 'Incoming'} {call.call_type} •{' '}
            {formatDuration(call.duration_seconds, call.status)}
          </Text>
        </View>

        <View style={styles.langBridge}>
          <Ionicons
            name="language-outline"
            size={12}
            color={Colors.brandSecondary}
          />
          <Text style={styles.langPair}>
            {call.caller_language_code.toUpperCase()} ↔{' '}
            {call.callee_language_code.toUpperCase()}
          </Text>
        </View>
      </View>

      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`Call ${peer.full_name} again`}
        onPress={onRedial}
        style={styles.redialBtn}
        hitSlop={8}
      >
        <Ionicons
          name={call.call_type === 'video' ? 'videocam' : 'call'}
          size={18}
          color={Colors.brandSecondary}
        />
      </Pressable>
    </View>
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
  body: {
    flex: 1,
    gap: 4,
  },
  topRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    gap: Spacing.xs,
  },
  name: {
    ...Typography.bodyMedium,
    fontWeight: '600',
    color: Colors.textPrimary,
    flex: 1,
  },
  time: {
    ...Typography.caption,
    color: Colors.textMuted,
  },
  subRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
  },
  statusText: {
    ...Typography.caption,
    color: Colors.textSecondary,
  },
  missedText: {
    color: Colors.danger,
  },
  langBridge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
  },
  langPair: {
    ...Typography.caption,
    color: Colors.brandSecondary,
    fontWeight: '600',
  },
  redialBtn: {
    width: 38,
    height: 38,
    borderRadius: Radii.full,
    backgroundColor: Colors.surfaceElevated,
    borderWidth: 1,
    borderColor: Colors.border,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
