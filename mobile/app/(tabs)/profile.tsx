import React, { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useRouter } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';

import { Avatar } from '../../src/components/Avatar';
import { Button } from '../../src/components/Button';
import { IntegrationBanner } from '../../src/components/IntegrationBanner';
import { LanguageBadge } from '../../src/components/LanguageBadge';
import { ScreenContainer } from '../../src/components/ScreenContainer';
import { Colors, Radii, Spacing, Typography } from '../../src/constants/tokens';
import { useAuth } from '../../src/context/AuthContext';
import { useCall } from '../../src/context/CallContext';
import { API_BASE_URL } from '../../src/services/api';

export default function ProfileScreen() {
  const { user, isPreviewMode, logout } = useAuth();
  const { signalingConnected } = useCall();
  const router = useRouter();
  const [loggingOut, setLoggingOut] = useState(false);

  const pref = user?.language_preference;

  const handleLogout = async () => {
    setLoggingOut(true);
    try {
      await logout();
      router.replace('/(auth)/login');
    } finally {
      setLoggingOut(false);
    }
  };

  return (
    <ScreenContainer>
      <ScrollView
        contentContainerStyle={styles.content}
        showsVerticalScrollIndicator={false}
      >
        <Text style={styles.screenTitle}>Profile</Text>

        {/* Identity Card */}
        <View style={styles.profileCard}>
          <Avatar name={user?.full_name || 'BridgeTalk User'} size={68} online />
          <View style={styles.identity}>
            <Text style={styles.name}>{user?.full_name}</Text>
            <Text style={styles.handle}>
              @{user?.username} • {user?.email}
            </Text>
            {user?.status_message ? (
              <Text style={styles.status}>{user.status_message}</Text>
            ) : null}
          </View>
        </View>

        {user?.bio ? (
          <View style={styles.card}>
            <Text style={styles.cardLabel}>Bio</Text>
            <Text style={styles.cardBody}>{user.bio}</Text>
          </View>
        ) : null}

        {/* Language Settings Card */}
        <View style={styles.card}>
          <View style={styles.cardHeader}>
            <Text style={styles.cardHeading}>Language Preferences</Text>
            <Pressable
              onPress={() => router.push('/(onboarding)/language-preferences')}
            >
              <Text style={styles.editLink}>Edit</Text>
            </Pressable>
          </View>

          <View style={styles.prefRow}>
            <Text style={styles.prefLabel}>Primary Spoken</Text>
            <LanguageBadge code={pref?.spoken_language_code} />
          </View>
          <View style={styles.prefRow}>
            <Text style={styles.prefLabel}>Live Captions</Text>
            <LanguageBadge code={pref?.preferred_caption_language_code} />
          </View>
          <View style={styles.prefRow}>
            <Text style={styles.prefLabel}>Translated Voice Out</Text>
            <LanguageBadge code={pref?.preferred_voice_output_language_code} />
          </View>
          <View style={styles.prefRow}>
            <Text style={styles.prefLabel}>Voice Profile</Text>
            <Text style={styles.prefValue}>
              {pref?.voice_gender_preference
                ? pref.voice_gender_preference.charAt(0).toUpperCase() +
                  pref.voice_gender_preference.slice(1)
                : 'Neutral'}
            </Text>
          </View>
        </View>

        <Pressable
          style={styles.menuRow}
          onPress={() => router.push('/(onboarding)/profile-setup')}
        >
          <Ionicons
            name="person-outline"
            size={20}
            color={Colors.brandSecondary}
          />
          <Text style={styles.menuText}>Edit Profile Details</Text>
          <Ionicons
            name="chevron-forward"
            size={18}
            color={Colors.textMuted}
          />
        </Pressable>

        {/* Connection Diagnostics Card */}
        <View style={styles.card}>
          <Text style={styles.cardHeading}>Backend & Signaling</Text>
          <View style={styles.prefRow}>
            <Text style={styles.prefLabel}>Signaling WebSocket</Text>
            <Text
              style={[
                styles.prefValue,
                {
                  color: isPreviewMode
                    ? Colors.textSecondary
                    : signalingConnected
                    ? Colors.success
                    : Colors.warning,
                },
              ]}
            >
              {isPreviewMode
                ? 'Offline Preview'
                : signalingConnected
                ? 'Connected'
                : 'Reconnecting'}
            </Text>
          </View>
          <View style={styles.prefRow}>
            <Text style={styles.prefLabel}>API Endpoint</Text>
            <Text style={styles.endpointValue} numberOfLines={1}>
              {API_BASE_URL}
            </Text>
          </View>
        </View>

        {/* Honest Integration Notice */}
        <IntegrationBanner
          tone="info"
          title="LiveKit Calling, Captions & Translated Voice"
          description={
            isPreviewMode
              ? 'Running in Offline Preview Mode. Sign in with the FastAPI backend to use LiveKit 1-to-1 calling, live translated captions, and streaming translated audio.'
              : 'LiveKit 1-to-1 voice/video calling, streaming translated captions (ASR + MT), and streaming translated audio (TTS) are active with explicit per-call consent and distinct studio voices.'
          }
        />

        <Button
          label="Log Out"
          variant="danger"
          onPress={handleLogout}
          loading={loggingOut}
          leftIcon={
            <Ionicons name="log-out-outline" size={18} color={Colors.danger} />
          }
        />
      </ScrollView>
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  content: {
    paddingHorizontal: Spacing.lg,
    paddingTop: Spacing.md,
    paddingBottom: Spacing.xxl,
    gap: Spacing.md,
  },
  screenTitle: {
    ...Typography.title,
    color: Colors.textPrimary,
  },
  profileCard: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: Spacing.md,
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
    borderRadius: Radii.lg,
    padding: Spacing.md,
  },
  identity: {
    flex: 1,
    gap: 3,
  },
  name: {
    ...Typography.heading,
    color: Colors.textPrimary,
  },
  handle: {
    ...Typography.caption,
    color: Colors.textSecondary,
  },
  status: {
    ...Typography.caption,
    color: Colors.brandTeal,
    marginTop: 2,
  },
  card: {
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
    borderRadius: Radii.lg,
    padding: Spacing.md,
    gap: Spacing.sm,
  },
  cardHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  cardHeading: {
    ...Typography.heading,
    color: Colors.textPrimary,
  },
  cardLabel: {
    ...Typography.label,
    color: Colors.textMuted,
  },
  cardBody: {
    ...Typography.body,
    color: Colors.textSecondary,
  },
  editLink: {
    ...Typography.label,
    color: Colors.brandSecondary,
  },
  prefRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingVertical: 4,
  },
  prefLabel: {
    ...Typography.body,
    color: Colors.textSecondary,
  },
  prefValue: {
    ...Typography.bodyMedium,
    color: Colors.textPrimary,
  },
  endpointValue: {
    ...Typography.caption,
    color: Colors.textSecondary,
    maxWidth: '62%',
    textAlign: 'right',
  },
  menuRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: Spacing.sm,
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
    borderRadius: Radii.md,
    padding: Spacing.md,
  },
  menuText: {
    flex: 1,
    ...Typography.bodyMedium,
    color: Colors.textPrimary,
  },
});
