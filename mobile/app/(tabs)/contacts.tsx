import React, { useEffect, useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { useRouter } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';

import { Avatar } from '../../src/components/Avatar';
import { ContactCard } from '../../src/components/ContactCard';
import { LanguageBadge } from '../../src/components/LanguageBadge';
import { ScreenContainer } from '../../src/components/ScreenContainer';
import { Colors, Radii, Spacing, Typography } from '../../src/constants/tokens';
import { useAuth } from '../../src/context/AuthContext';
import { useCall } from '../../src/context/CallContext';
import { apiClient, ApiError } from '../../src/services/api';
import { UserSummary } from '../../src/types/domain';

export default function ContactsScreen() {
  const {
    contacts,
    accessToken,
    isPreviewMode,
    addContactByUserId,
    refreshWorkspaceData,
  } = useAuth();
  const { startOutgoingCall } = useCall();
  const router = useRouter();

  const [query, setQuery] = useState('');
  const [favoritesOnly, setFavoritesOnly] = useState(false);
  const [discoverable, setDiscoverable] = useState<UserSummary[]>([]);
  const [refreshing, setRefreshing] = useState(false);
  const [addingUserId, setAddingUserId] = useState<string | null>(null);

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      await refreshWorkspaceData();
    } finally {
      setRefreshing(false);
    }
  };

  const handleAddContact = async (person: UserSummary) => {
    setAddingUserId(person.id);
    try {
      await addContactByUserId(person.id);
    } catch (err) {
      Alert.alert(
        'Unable to Add Contact',
        err instanceof ApiError ? err.detail : 'Please check your network connection.'
      );
    } finally {
      setAddingUserId(null);
    }
  };

  const filteredContacts = contacts.filter((c) => {
    if (favoritesOnly && !c.is_favorite) return false;
    const needle = query.trim().toLowerCase();
    if (!needle) return true;
    return (
      c.contact_user.full_name.toLowerCase().includes(needle) ||
      c.contact_user.username.toLowerCase().includes(needle) ||
      (c.nickname?.toLowerCase().includes(needle) ?? false) ||
      (c.contact_user.spoken_language_code?.toLowerCase().includes(needle) ??
        false)
    );
  });

  useEffect(() => {
    if (isPreviewMode || !accessToken || query.trim().length < 2) {
      setDiscoverable([]);
      return;
    }
    let active = true;
    apiClient
      .searchUsers(accessToken, query.trim())
      .then((results) => {
        if (!active) return;
        const existingIds = new Set(contacts.map((c) => c.contact_user_id));
        setDiscoverable(results.filter((u) => !existingIds.has(u.id)));
      })
      .catch(() => {
        if (active) setDiscoverable([]);
      });
    return () => {
      active = false;
    };
  }, [accessToken, contacts, isPreviewMode, query]);

  const launchCall = (callType: 'voice' | 'video', peerId: string) => {
    startOutgoingCall(peerId, callType);
  };

  return (
    <ScreenContainer>
      <View style={styles.container}>
        <View style={styles.header}>
          <Text style={styles.title}>Contacts</Text>
          <Text style={styles.subtitle}>
            Search by name, username, or language code (en, ta, hi, te, ml, kn)
          </Text>
        </View>

        <View style={styles.searchBar}>
          <Ionicons name="search-outline" size={18} color={Colors.textMuted} />
          <TextInput
            value={query}
            onChangeText={setQuery}
            placeholder="Search contacts or directory..."
            placeholderTextColor={Colors.textMuted}
            style={styles.searchInput}
          />
          {query ? (
            <Pressable onPress={() => setQuery('')} hitSlop={8}>
              <Ionicons
                name="close-circle"
                size={18}
                color={Colors.textMuted}
              />
            </Pressable>
          ) : null}
        </View>

        <View style={styles.filterRow}>
          <Pressable
            onPress={() => setFavoritesOnly(false)}
            style={[styles.filterPill, !favoritesOnly && styles.filterActive]}
          >
            <Text
              style={[
                styles.filterText,
                !favoritesOnly && styles.filterTextActive,
              ]}
            >
              All ({contacts.length})
            </Text>
          </Pressable>
          <Pressable
            onPress={() => setFavoritesOnly(true)}
            style={[styles.filterPill, favoritesOnly && styles.filterActive]}
          >
            <Text
              style={[
                styles.filterText,
                favoritesOnly && styles.filterTextActive,
              ]}
            >
              Favorites
            </Text>
          </Pressable>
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
          {filteredContacts.length === 0 ? (
            <View style={styles.emptyBox}>
              <Ionicons
                name="people-outline"
                size={32}
                color={Colors.textMuted}
              />
              <Text style={styles.emptyTitle}>No matching contacts</Text>
              <Text style={styles.emptyDesc}>
                Try searching with another name or language code.
              </Text>
            </View>
          ) : (
            filteredContacts.map((contact) => (
              <ContactCard
                key={contact.id}
                contact={contact}
                onPress={() => router.push(`/contacts/${contact.id}`)}
                onVoiceCall={() => launchCall('voice', contact.contact_user.id)}
                onVideoCall={() => launchCall('video', contact.contact_user.id)}
              />
            ))
          )}

          {discoverable.length > 0 ? (
            <View style={styles.directorySection}>
              <Text style={styles.directoryHeading}>BridgeTalk Directory</Text>
              {discoverable.map((person) => (
                <View key={person.id} style={styles.directoryCard}>
                  <Avatar name={person.full_name} size={42} />
                  <View style={styles.directoryInfo}>
                    <Text style={styles.directoryName}>{person.full_name}</Text>
                    <View style={styles.directoryMeta}>
                      <LanguageBadge
                        code={person.spoken_language_code}
                        compact
                      />
                      <Text style={styles.directoryHandle}>
                        @{person.username}
                      </Text>
                    </View>
                  </View>
                  <Pressable
                    disabled={addingUserId === person.id}
                    onPress={() => handleAddContact(person)}
                    style={styles.addBtn}
                  >
                    {addingUserId === person.id ? (
                      <ActivityIndicator size="small" color={Colors.textOnBrand} />
                    ) : (
                      <>
                        <Ionicons
                          name="person-add-outline"
                          size={16}
                          color={Colors.textOnBrand}
                        />
                        <Text style={styles.addBtnText}>Add</Text>
                      </>
                    )}
                  </Pressable>
                </View>
              ))}
            </View>
          ) : null}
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
  searchBar: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: Spacing.xs,
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
    borderRadius: Radii.md,
    paddingHorizontal: Spacing.md,
    minHeight: 46,
  },
  searchInput: {
    flex: 1,
    ...Typography.body,
    color: Colors.textPrimary,
  },
  filterRow: {
    flexDirection: 'row',
    gap: Spacing.xs,
  },
  filterPill: {
    paddingHorizontal: Spacing.md,
    paddingVertical: 7,
    borderRadius: Radii.full,
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
  },
  filterActive: {
    backgroundColor: Colors.infoSoft,
    borderColor: Colors.brandSecondary,
  },
  filterText: {
    ...Typography.label,
    color: Colors.textSecondary,
  },
  filterTextActive: {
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
  directorySection: {
    marginTop: Spacing.md,
    gap: Spacing.sm,
  },
  directoryHeading: {
    ...Typography.label,
    color: Colors.textSecondary,
  },
  directoryCard: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
    borderRadius: Radii.md,
    padding: Spacing.sm + 2,
    gap: Spacing.sm,
  },
  directoryInfo: {
    flex: 1,
    gap: 4,
  },
  directoryName: {
    ...Typography.bodyMedium,
    color: Colors.textPrimary,
    fontWeight: '600',
  },
  directoryMeta: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  directoryHandle: {
    ...Typography.caption,
    color: Colors.textMuted,
  },
  addBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    backgroundColor: Colors.brandPrimary,
    borderRadius: Radii.sm,
    paddingHorizontal: Spacing.sm,
    paddingVertical: 7,
  },
  addBtnText: {
    ...Typography.caption,
    color: Colors.textOnBrand,
    fontWeight: '700',
  },
});
