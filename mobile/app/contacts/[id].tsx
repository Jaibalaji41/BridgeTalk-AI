import React, { useState } from 'react';
import { Alert, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';

import { Avatar } from '../../src/components/Avatar';
import { Button } from '../../src/components/Button';
import { LanguageBadge } from '../../src/components/LanguageBadge';
import { ScreenContainer } from '../../src/components/ScreenContainer';
import { Colors, Radii, Spacing, Typography } from '../../src/constants/tokens';
import { useAuth } from '../../src/context/AuthContext';
import { useCall } from '../../src/context/CallContext';
import { getLanguageMeta } from '../../src/data/mockData';
import { apiClient, ApiError } from '../../src/services/api';

export default function ContactProfileScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const {
    user,
    accessToken,
    isPreviewMode,
    contacts,
    toggleFavoriteContact,
    refreshWorkspaceData,
  } = useAuth();
  const { startOutgoingCall } = useCall();
  const router = useRouter();
  const [safetyBusy, setSafetyBusy] = useState(false);

  const contact = contacts.find((c) => c.id === id);

  if (!contact) {
    return (
      <ScreenContainer edges={['top', 'bottom']}>
        <View style={styles.notFound}>
          <Text style={styles.notFoundTitle}>Contact not found</Text>
          <Button label="Go Back" onPress={() => router.back()} />
        </View>
      </ScreenContainer>
    );
  }

  const displayName = contact.nickname || contact.contact_user.full_name;
  const myLang = getLanguageMeta(user?.language_preference?.spoken_language_code);
  const peerLang = getLanguageMeta(contact.contact_user.spoken_language_code);

  const startCall = (type: 'voice' | 'video') => {
    startOutgoingCall(contact.contact_user.id, type);
  };

  const handleToggleBlock = async () => {
    if (!accessToken || isPreviewMode) return;
    const nextBlocked = !contact.is_blocked;
    setSafetyBusy(true);
    try {
      if (nextBlocked) {
        await apiClient.blockUser(accessToken, contact.contact_user.id);
      } else {
        await apiClient.unblockUser(accessToken, contact.contact_user.id);
      }
      await refreshWorkspaceData();
    } catch (err) {
      Alert.alert(
        'Action Failed',
        err instanceof ApiError ? err.detail : 'Could not update block status.'
      );
    } finally {
      setSafetyBusy(false);
    }
  };

  const handleReportUser = () => {
    if (!accessToken || isPreviewMode) return;
    Alert.alert(
      `Report ${displayName}`,
      'Select a reason to submit a safety report and block this user:',
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'Harassment or Abuse',
          style: 'destructive',
          onPress: async () => {
            setSafetyBusy(true);
            try {
              await apiClient.reportUser(accessToken, {
                reported_user_id: contact.contact_user.id,
                reason: 'harassment',
                also_block: true,
              });
              await refreshWorkspaceData();
              Alert.alert('Reported', 'User reported and blocked.');
            } catch (err) {
              Alert.alert(
                'Report Failed',
                err instanceof ApiError ? err.detail : 'Unable to submit report.'
              );
            } finally {
              setSafetyBusy(false);
            }
          },
        },
        {
          text: 'Spam / Unwanted Calls',
          style: 'destructive',
          onPress: async () => {
            setSafetyBusy(true);
            try {
              await apiClient.reportUser(accessToken, {
                reported_user_id: contact.contact_user.id,
                reason: 'spam',
                also_block: true,
              });
              await refreshWorkspaceData();
              Alert.alert('Reported', 'User reported and blocked.');
            } catch (err) {
              Alert.alert(
                'Report Failed',
                err instanceof ApiError ? err.detail : 'Unable to submit report.'
              );
            } finally {
              setSafetyBusy(false);
            }
          },
        },
      ]
    );
  };

  return (
    <ScreenContainer edges={['top', 'bottom']}>
      <ScrollView contentContainerStyle={styles.content}>
        <View style={styles.topBar}>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Back"
            onPress={() => router.back()}
            style={styles.iconBtn}
          >
            <Ionicons name="arrow-back" size={20} color={Colors.textPrimary} />
          </Pressable>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Toggle favorite"
            onPress={() => toggleFavoriteContact(contact.id)}
            style={styles.iconBtn}
          >
            <Ionicons
              name={contact.is_favorite ? 'star' : 'star-outline'}
              size={20}
              color={contact.is_favorite ? Colors.warning : Colors.textPrimary}
            />
          </Pressable>
        </View>

        <View style={styles.hero}>
          <Avatar name={displayName} size={92} online />
          <Text style={styles.name}>{displayName}</Text>
          <Text style={styles.handle}>@{contact.contact_user.username}</Text>
          {contact.contact_user.status_message ? (
            <Text style={styles.status}>
              {contact.contact_user.status_message}
            </Text>
          ) : null}
        </View>

        <View style={styles.ctaRow}>
          <Button
            label="Voice Call"
            onPress={() => startCall('voice')}
            style={{ flex: 1 }}
            leftIcon={
              <Ionicons name="call" size={18} color={Colors.textOnBrand} />
            }
          />
          <Button
            label="Video Call"
            variant="secondary"
            onPress={() => startCall('video')}
            style={{ flex: 1 }}
            leftIcon={
              <Ionicons
                name="videocam"
                size={18}
                color={Colors.brandSecondary}
              />
            }
          />
        </View>

        <View style={styles.card}>
          <Text style={styles.cardTitle}>Translation Bridge</Text>
          <Text style={styles.cardSub}>
            Real-time captions & voice translation pair when calling{' '}
            {displayName.split(' ')[0]}
          </Text>
          <View style={styles.bridgeBox}>
            <View style={styles.bridgeCol}>
              <Text style={styles.bridgeLabel}>You speak</Text>
              <LanguageBadge code={myLang.code} />
            </View>
            <Ionicons
              name="swap-horizontal"
              size={20}
              color={Colors.brandSecondary}
            />
            <View style={styles.bridgeCol}>
              <Text style={styles.bridgeLabel}>They speak</Text>
              <LanguageBadge code={peerLang.code} />
            </View>
          </View>
        </View>

        {contact.contact_user.bio ? (
          <View style={styles.card}>
            <Text style={styles.cardTitle}>About</Text>
            <Text style={styles.bioText}>{contact.contact_user.bio}</Text>
          </View>
        ) : null}

        {!isPreviewMode ? (
          <View style={styles.safetySection}>
            <Button
              label={contact.is_blocked ? 'Unblock Contact' : 'Block Contact'}
              variant="secondary"
              loading={safetyBusy}
              onPress={handleToggleBlock}
              leftIcon={
                <Ionicons
                  name="ban-outline"
                  size={18}
                  color={contact.is_blocked ? Colors.success : Colors.warning}
                />
              }
            />
            <Button
              label="Report & Block User"
              variant="danger"
              disabled={safetyBusy}
              onPress={handleReportUser}
              leftIcon={
                <Ionicons name="flag-outline" size={18} color={Colors.danger} />
              }
            />
          </View>
        ) : null}
      </ScrollView>
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  content: {
    paddingHorizontal: Spacing.lg,
    paddingVertical: Spacing.md,
    gap: Spacing.lg,
  },
  topBar: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  iconBtn: {
    width: 42,
    height: 42,
    borderRadius: Radii.full,
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
    alignItems: 'center',
    justifyContent: 'center',
  },
  hero: {
    alignItems: 'center',
    gap: 6,
    paddingVertical: Spacing.sm,
  },
  name: {
    ...Typography.display,
    color: Colors.textPrimary,
    marginTop: Spacing.xs,
  },
  handle: {
    ...Typography.body,
    color: Colors.textSecondary,
  },
  status: {
    ...Typography.caption,
    color: Colors.brandTeal,
    marginTop: 2,
  },
  ctaRow: {
    flexDirection: 'row',
    gap: Spacing.sm,
  },
  card: {
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
    borderRadius: Radii.lg,
    padding: Spacing.md,
    gap: Spacing.sm,
  },
  cardTitle: {
    ...Typography.heading,
    color: Colors.textPrimary,
  },
  cardSub: {
    ...Typography.caption,
    color: Colors.textSecondary,
  },
  bridgeBox: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    backgroundColor: Colors.surfaceElevated,
    borderRadius: Radii.md,
    padding: Spacing.md,
    marginTop: Spacing.xxs,
  },
  bridgeCol: {
    gap: 6,
  },
  bridgeLabel: {
    ...Typography.caption,
    color: Colors.textMuted,
  },
  bioText: {
    ...Typography.body,
    color: Colors.textSecondary,
  },
  safetySection: {
    gap: Spacing.sm,
    marginTop: Spacing.xs,
  },
  notFound: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    padding: Spacing.xl,
    gap: Spacing.md,
  },
  notFoundTitle: {
    ...Typography.heading,
    color: Colors.textPrimary,
  },
});
