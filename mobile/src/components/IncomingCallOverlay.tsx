import React from 'react';
import { Modal, Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';

import { Colors, Radii, Spacing, Typography } from '../constants/tokens';
import { CallSessionItem } from '../types/domain';
import { Avatar } from './Avatar';
import { LanguageBadge } from './LanguageBadge';

interface IncomingCallOverlayProps {
  visible: boolean;
  call: CallSessionItem | null;
  remainingSeconds: number;
  busy: boolean;
  error: string | null;
  onAccept: () => void;
  onReject: () => void;
}

export function IncomingCallOverlay({
  visible,
  call,
  remainingSeconds,
  busy,
  error,
  onAccept,
  onReject,
}: IncomingCallOverlayProps) {
  if (!call) return null;

  const isVideo = call.call_type === 'video';

  return (
    <Modal
      visible={visible}
      animationType="slide"
      transparent={false}
      statusBarTranslucent
    >
      <LinearGradient
        colors={Colors.gradientHero}
        style={styles.container}
        start={{ x: 0, y: 0 }}
        end={{ x: 1, y: 1 }}
      >
        <View style={styles.topTag}>
          <Ionicons
            name={isVideo ? 'videocam' : 'call'}
            size={16}
            color={Colors.brandTeal}
          />
          <Text style={styles.topTagText}>
            INCOMING {isVideo ? 'VIDEO' : 'VOICE'} CALL • {remainingSeconds}s
          </Text>
        </View>

        <View style={styles.center}>
          <View style={styles.pulseRing}>
            <Avatar name={call.caller.full_name} size={112} />
          </View>
          <Text style={styles.callerName}>{call.caller.full_name}</Text>
          <Text style={styles.callerHandle}>@{call.caller.username}</Text>

          <View style={styles.bridgeRow}>
            <LanguageBadge code={call.caller_language_code} compact />
            <Ionicons
              name="swap-horizontal"
              size={16}
              color={Colors.brandSecondary}
            />
            <LanguageBadge code={call.callee_language_code} compact />
          </View>
        </View>

        {error ? (
          <View style={styles.errorBox}>
            <Text style={styles.errorText}>{error}</Text>
          </View>
        ) : null}

        <View style={styles.actionsRow}>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Decline Call"
            disabled={busy}
            onPress={onReject}
            style={styles.actionCol}
          >
            <View style={[styles.circleBtn, styles.rejectBtn]}>
              <Ionicons
                name="call"
                size={28}
                color={Colors.textOnBrand}
                style={{ transform: [{ rotate: '135deg' }] }}
              />
            </View>
            <Text style={styles.actionLabel}>Decline</Text>
          </Pressable>

          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Accept Call"
            disabled={busy}
            onPress={onAccept}
            style={styles.actionCol}
          >
            <View style={[styles.circleBtn, styles.acceptBtn]}>
              <Ionicons
                name={isVideo ? 'videocam' : 'call'}
                size={28}
                color={Colors.textOnBrand}
              />
            </View>
            <Text style={styles.actionLabel}>Accept</Text>
          </Pressable>
        </View>
      </LinearGradient>
    </Modal>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    paddingHorizontal: Spacing.xl,
    paddingVertical: Spacing.xxxl,
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  topTag: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    backgroundColor: Colors.surfaceGlass,
    borderWidth: 1,
    borderColor: Colors.borderStrong,
    borderRadius: Radii.full,
    paddingHorizontal: Spacing.md,
    paddingVertical: 8,
    marginTop: Spacing.lg,
  },
  topTagText: {
    ...Typography.caption,
    color: Colors.textPrimary,
    fontWeight: '700',
    letterSpacing: 0.8,
  },
  center: {
    alignItems: 'center',
    gap: Spacing.sm,
  },
  pulseRing: {
    padding: 10,
    borderRadius: 999,
    borderWidth: 2,
    borderColor: 'rgba(20, 184, 166, 0.45)',
    backgroundColor: 'rgba(37, 99, 235, 0.14)',
  },
  callerName: {
    ...Typography.display,
    color: Colors.textPrimary,
    marginTop: Spacing.sm,
    textAlign: 'center',
  },
  callerHandle: {
    ...Typography.body,
    color: Colors.textSecondary,
  },
  bridgeRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: Spacing.xs,
    marginTop: Spacing.xs,
  },
  errorBox: {
    backgroundColor: Colors.dangerSoft,
    borderWidth: 1,
    borderColor: 'rgba(239, 68, 68, 0.4)',
    borderRadius: Radii.md,
    padding: Spacing.md,
  },
  errorText: {
    ...Typography.caption,
    color: '#FCA5A5',
    textAlign: 'center',
  },
  actionsRow: {
    flexDirection: 'row',
    justifyContent: 'space-around',
    width: '100%',
    paddingHorizontal: Spacing.lg,
    marginBottom: Spacing.lg,
  },
  actionCol: {
    alignItems: 'center',
    gap: Spacing.xs,
  },
  circleBtn: {
    width: 72,
    height: 72,
    borderRadius: 36,
    alignItems: 'center',
    justifyContent: 'center',
  },
  rejectBtn: {
    backgroundColor: Colors.danger,
  },
  acceptBtn: {
    backgroundColor: Colors.success,
  },
  actionLabel: {
    ...Typography.bodyMedium,
    color: Colors.textPrimary,
    fontWeight: '600',
  },
});
