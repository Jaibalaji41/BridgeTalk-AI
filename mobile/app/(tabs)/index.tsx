import React, { useState } from 'react';
import {
  Alert,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { useRouter } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';

import { Avatar } from '../../src/components/Avatar';
import { CallHistoryCard } from '../../src/components/CallHistoryCard';
import { ContactCard } from '../../src/components/ContactCard';
import { IntegrationBanner } from '../../src/components/IntegrationBanner';
import { LanguageBadge } from '../../src/components/LanguageBadge';
import { ScreenContainer } from '../../src/components/ScreenContainer';
import { Colors, Radii, Spacing, Typography } from '../../src/constants/tokens';
import { useAuth } from '../../src/context/AuthContext';
import { useCall } from '../../src/context/CallContext';
import { getLanguageMeta } from '../../src/data/mockData';

export default function HomeDashboardScreen() {
  const { user, contacts, calls, isPreviewMode, refreshWorkspaceData } = useAuth();
  const { startOutgoingCall, signalingConnected } = useCall();
  const router = useRouter();
  const [refreshing, setRefreshing] = useState(false);

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      await refreshWorkspaceData();
    } finally {
      setRefreshing(false);
    }
  };

  const spokenMeta = getLanguageMeta(
    user?.language_preference?.spoken_language_code
  );
  const captionMeta = getLanguageMeta(
    user?.language_preference?.preferred_caption_language_code
  );

  const favoriteContacts = contacts.filter((c) => c.is_favorite).slice(0, 4);
  const displayContacts =
    favoriteContacts.length > 0 ? favoriteContacts : contacts.slice(0, 4);
  const recentCalls = calls.slice(0, 3);

  const launchCall = (callType: 'voice' | 'video', peerId: string) => {
    startOutgoingCall(peerId, callType);
  };

  return (
    <ScreenContainer>
      <ScrollView
        contentContainerStyle={styles.content}
        showsVerticalScrollIndicator={false}
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={handleRefresh}
            tintColor={Colors.brandSecondary}
          />
        }
      >
        {/* Top Greeting Bar */}
        <View style={styles.headerRow}>
          <View style={styles.greetingBlock}>
            <Text style={styles.eyebrow}>
              BRIDGETALK AI •{' '}
              {isPreviewMode
                ? 'PREVIEW'
                : signalingConnected
                ? 'SIGNALING ONLINE'
                : 'CONNECTING'}
            </Text>
            <Text style={styles.greeting}>
              Hello, {user?.full_name.split(' ')[0] || 'there'}
            </Text>
          </View>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Open Profile"
            onPress={() => router.push('/(tabs)/profile')}
          >
            <Avatar name={user?.full_name || 'User'} size={44} online />
          </Pressable>
        </View>

        {isPreviewMode ? (
          <IntegrationBanner
            tone="info"
            title="Offline Sample Workspace Active"
            description="Exploring with sample data. Connect the FastAPI + PostgreSQL backend to persist live accounts, contacts, and calls."
          />
        ) : null}

        {/* Active Language Bridge Hero Card */}
        <LinearGradient
          colors={Colors.gradientHero}
          start={{ x: 0, y: 0 }}
          end={{ x: 1, y: 1 }}
          style={styles.bridgeCard}
        >
          <View style={styles.bridgeTop}>
            <View style={styles.bridgeBadge}>
              <Ionicons
                name="language-outline"
                size={15}
                color={Colors.brandTeal}
              />
              <Text style={styles.bridgeBadgeText}>Active Language Bridge</Text>
            </View>
            <Pressable
              onPress={() => router.push('/(onboarding)/language-preferences')}
            >
              <Text style={styles.editLink}>Change</Text>
            </Pressable>
          </View>

          <View style={styles.pairRow}>
            <View style={styles.pairItem}>
              <Text style={styles.pairCaption}>You Speak</Text>
              <LanguageBadge code={spokenMeta.code} />
            </View>
            <Ionicons
              name="swap-horizontal"
              size={22}
              color={Colors.brandSecondary}
            />
            <View style={styles.pairItem}>
              <Text style={styles.pairCaption}>Live Captions</Text>
              <LanguageBadge code={captionMeta.code} />
            </View>
          </View>

          <View style={styles.quickActionRow}>
            <Pressable
              style={styles.quickActionBtn}
              onPress={() => {
                const first = contacts[0];
                if (first) {
                  launchCall('voice', first.contact_user.id);
                } else {
                  Alert.alert(
                    'No Contacts Yet',
                    'Search and add a BridgeTalk user from the Contacts tab to start a voice call.',
                    [
                      { text: 'Cancel', style: 'cancel' },
                      {
                        text: 'Find Contacts',
                        onPress: () => router.push('/(tabs)/contacts'),
                      },
                    ]
                  );
                }
              }}
            >
              <Ionicons name="call" size={18} color={Colors.textOnBrand} />
              <Text style={styles.quickActionText}>Start Voice Call</Text>
            </Pressable>
            <Pressable
              style={[styles.quickActionBtn, styles.quickActionVideo]}
              onPress={() => {
                const first = contacts[0];
                if (first) {
                  launchCall('video', first.contact_user.id);
                } else {
                  Alert.alert(
                    'No Contacts Yet',
                    'Search and add a BridgeTalk user from the Contacts tab to start a video call.',
                    [
                      { text: 'Cancel', style: 'cancel' },
                      {
                        text: 'Find Contacts',
                        onPress: () => router.push('/(tabs)/contacts'),
                      },
                    ]
                  );
                }
              }}
            >
              <Ionicons name="videocam" size={18} color={Colors.textOnBrand} />
              <Text style={styles.quickActionText}>Start Video Call</Text>
            </Pressable>
          </View>
        </LinearGradient>

        {/* Favorite / Priority Contacts */}
        <View style={styles.section}>
          <View style={styles.sectionHeader}>
            <Text style={styles.sectionTitle}>Quick Contacts</Text>
            <Pressable onPress={() => router.push('/(tabs)/contacts')}>
              <Text style={styles.seeAll}>See all</Text>
            </Pressable>
          </View>

          <View style={styles.listStack}>
            {displayContacts.length === 0 ? (
              <Pressable
                onPress={() => router.push('/(tabs)/contacts')}
                style={styles.emptyCard}
              >
                <Ionicons
                  name="person-add-outline"
                  size={20}
                  color={Colors.brandSecondary}
                />
                <View style={styles.emptyCopy}>
                  <Text style={styles.emptyTitle}>No contacts added yet</Text>
                  <Text style={styles.emptySubtitle}>
                    Tap here to search registered users and add your first contact.
                  </Text>
                </View>
              </Pressable>
            ) : (
              displayContacts.map((contact) => (
                <ContactCard
                  key={contact.id}
                  contact={contact}
                  onPress={() => router.push(`/contacts/${contact.id}`)}
                  onVoiceCall={() => launchCall('voice', contact.contact_user.id)}
                  onVideoCall={() => launchCall('video', contact.contact_user.id)}
                />
              ))
            )}
          </View>
        </View>

        {/* Recent Calls */}
        <View style={styles.section}>
          <View style={styles.sectionHeader}>
            <Text style={styles.sectionTitle}>Recent Calls</Text>
            <Pressable onPress={() => router.push('/(tabs)/history')}>
              <Text style={styles.seeAll}>Full history</Text>
            </Pressable>
          </View>

          <View style={styles.listStack}>
            {recentCalls.length === 0 ? (
              <View style={styles.emptyCard}>
                <Ionicons
                  name="time-outline"
                  size={20}
                  color={Colors.textMuted}
                />
                <View style={styles.emptyCopy}>
                  <Text style={styles.emptyTitle}>No recent calls</Text>
                  <Text style={styles.emptySubtitle}>
                    Completed, missed, and declined calls will appear here.
                  </Text>
                </View>
              </View>
            ) : (
              recentCalls.map((call) => {
                const isOutgoing = call.caller_id === user?.id;
                const peer = isOutgoing ? call.callee : call.caller;
                return (
                  <CallHistoryCard
                    key={call.id}
                    call={call}
                    currentUserId={user?.id || ''}
                    onRedial={() => launchCall(call.call_type, peer.id)}
                  />
                );
              })
            )}
          </View>
        </View>
      </ScrollView>
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  content: {
    paddingHorizontal: Spacing.lg,
    paddingTop: Spacing.md,
    paddingBottom: Spacing.xxl,
    gap: Spacing.lg,
  },
  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  greetingBlock: {
    gap: 2,
  },
  eyebrow: {
    ...Typography.caption,
    color: Colors.brandSecondary,
    fontWeight: '700',
    letterSpacing: 1.1,
  },
  greeting: {
    ...Typography.title,
    color: Colors.textPrimary,
  },
  bridgeCard: {
    borderRadius: Radii.xl,
    borderWidth: 1,
    borderColor: Colors.borderStrong,
    padding: Spacing.lg,
    gap: Spacing.md,
  },
  bridgeTop: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  bridgeBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  bridgeBadgeText: {
    ...Typography.label,
    color: Colors.textPrimary,
  },
  editLink: {
    ...Typography.label,
    color: Colors.brandSecondary,
  },
  pairRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    backgroundColor: Colors.surfaceGlass,
    borderRadius: Radii.md,
    padding: Spacing.md,
  },
  pairItem: {
    gap: 6,
  },
  pairCaption: {
    ...Typography.caption,
    color: Colors.textMuted,
  },
  quickActionRow: {
    flexDirection: 'row',
    gap: Spacing.sm,
  },
  quickActionBtn: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    backgroundColor: Colors.brandPrimary,
    borderRadius: Radii.md,
    paddingVertical: Spacing.sm + 2,
  },
  quickActionVideo: {
    backgroundColor: Colors.brandTeal,
  },
  quickActionText: {
    ...Typography.label,
    color: Colors.textOnBrand,
  },
  section: {
    gap: Spacing.sm,
  },
  sectionHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  sectionTitle: {
    ...Typography.heading,
    color: Colors.textPrimary,
  },
  seeAll: {
    ...Typography.label,
    color: Colors.brandSecondary,
  },
  listStack: {
    gap: Spacing.sm,
  },
  emptyCard: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: Spacing.sm,
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
    borderRadius: Radii.md,
    padding: Spacing.md,
  },
  emptyCopy: {
    flex: 1,
    gap: 2,
  },
  emptyTitle: {
    ...Typography.bodyMedium,
    color: Colors.textPrimary,
    fontWeight: '600',
  },
  emptySubtitle: {
    ...Typography.caption,
    color: Colors.textSecondary,
  },
});
