import React, { useState } from 'react';
import {
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';

import { CallHistoryCard } from '../../src/components/CallHistoryCard';
import { ScreenContainer } from '../../src/components/ScreenContainer';
import { Colors, Radii, Spacing, Typography } from '../../src/constants/tokens';
import { useAuth } from '../../src/context/AuthContext';
import { useCall } from '../../src/context/CallContext';

type FilterMode = 'all' | 'voice' | 'video';

export default function CallHistoryScreen() {
  const { user, calls, refreshWorkspaceData } = useAuth();
  const { startOutgoingCall } = useCall();
  const [filter, setFilter] = useState<FilterMode>('all');
  const [refreshing, setRefreshing] = useState(false);

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      await refreshWorkspaceData();
    } finally {
      setRefreshing(false);
    }
  };

  const filteredCalls = calls.filter((item) =>
    filter === 'all' ? true : item.call_type === filter
  );

  return (
    <ScreenContainer>
      <View style={styles.container}>
        <View style={styles.header}>
          <Text style={styles.title}>Call History</Text>
          <Text style={styles.subtitle}>
            Recent multilingual voice and video sessions
          </Text>
        </View>

        <View style={styles.filterRow}>
          {(['all', 'voice', 'video'] as const).map((mode) => {
            const active = filter === mode;
            return (
              <Pressable
                key={mode}
                onPress={() => setFilter(mode)}
                style={[styles.pill, active && styles.pillActive]}
              >
                <Text style={[styles.pillText, active && styles.pillTextActive]}>
                  {mode === 'all'
                    ? 'All'
                    : mode === 'voice'
                    ? 'Voice'
                    : 'Video'}
                </Text>
              </Pressable>
            );
          })}
        </View>

        <ScrollView
          contentContainerStyle={styles.list}
          showsVerticalScrollIndicator={false}
          refreshControl={
            <RefreshControl
              refreshing={refreshing}
              onRefresh={handleRefresh}
              tintColor={Colors.brandSecondary}
            />
          }
        >
          {filteredCalls.length === 0 ? (
            <View style={styles.emptyBox}>
              <Ionicons
                name="time-outline"
                size={32}
                color={Colors.textMuted}
              />
              <Text style={styles.emptyTitle}>No calls recorded</Text>
              <Text style={styles.emptyDesc}>
                Start a voice or video call from your contacts list.
              </Text>
            </View>
          ) : (
            filteredCalls.map((call) => {
              const isOutgoing = call.caller_id === user?.id;
              const peer = isOutgoing ? call.callee : call.caller;
              return (
                <CallHistoryCard
                  key={call.id}
                  call={call}
                  currentUserId={user?.id || ''}
                  onRedial={() => startOutgoingCall(peer.id, call.call_type)}
                />
              );
            })
          )}
        </ScrollView>
      </View>
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    paddingHorizontal: Spacing.lg,
    paddingTop: Spacing.md,
    gap: Spacing.md,
  },
  header: {
    gap: 4,
  },
  title: {
    ...Typography.title,
    color: Colors.textPrimary,
  },
  subtitle: {
    ...Typography.caption,
    color: Colors.textSecondary,
  },
  filterRow: {
    flexDirection: 'row',
    gap: Spacing.xs,
  },
  pill: {
    paddingHorizontal: Spacing.md,
    paddingVertical: 7,
    borderRadius: Radii.full,
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
  },
  pillActive: {
    backgroundColor: Colors.infoSoft,
    borderColor: Colors.brandSecondary,
  },
  pillText: {
    ...Typography.label,
    color: Colors.textSecondary,
  },
  pillTextActive: {
    color: Colors.brandSecondary,
  },
  list: {
    gap: Spacing.sm,
    paddingBottom: Spacing.xxl,
  },
  emptyBox: {
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: Spacing.xxxl,
    gap: Spacing.xs,
  },
  emptyTitle: {
    ...Typography.heading,
    color: Colors.textPrimary,
  },
  emptyDesc: {
    ...Typography.body,
    color: Colors.textSecondary,
    textAlign: 'center',
  },
});
