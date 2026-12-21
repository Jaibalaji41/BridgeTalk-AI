import React, { useState } from 'react';
import {
  KeyboardAvoidingView,
  Platform,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { useRouter } from 'expo-router';

import { Avatar } from '../../src/components/Avatar';
import { Button } from '../../src/components/Button';
import { InputField } from '../../src/components/InputField';
import { ScreenContainer } from '../../src/components/ScreenContainer';
import { Colors, Radii, Spacing, Typography } from '../../src/constants/tokens';
import { useAuth } from '../../src/context/AuthContext';
import { ApiError } from '../../src/services/api';

export default function ProfileSetupScreen() {
  const { user, updateProfileSetup } = useAuth();
  const router = useRouter();

  const [fullName, setFullName] = useState(user?.full_name || '');
  const [username, setUsername] = useState(user?.username || '');
  const [bio, setBio] = useState(user?.bio || '');
  const [statusMessage, setStatusMessage] = useState(
    user?.status_message || 'Available for multilingual calls'
  );
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSave = async () => {
    setError(null);
    if (fullName.trim().length < 2 || username.trim().length < 3) {
      setError('Please enter a valid full name and username.');
      return;
    }

    setLoading(true);
    try {
      await updateProfileSetup({
        full_name: fullName.trim(),
        username: username.trim().toLowerCase(),
        bio: bio.trim(),
        status_message: statusMessage.trim(),
      });
      router.push('/(onboarding)/language-preferences');
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : 'Unable to save profile details.'
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <ScreenContainer edges={['top', 'bottom']}>
      <KeyboardAvoidingView
        style={{ flex: 1 }}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
        <ScrollView
          contentContainerStyle={styles.content}
          keyboardShouldPersistTaps="handled"
        >
          <View style={styles.stepHeader}>
            <Text style={styles.stepLabel}>STEP 1 OF 2</Text>
            <Text style={styles.title}>Set up your profile</Text>
            <Text style={styles.subtitle}>
              Help contacts recognize you and know when you are ready to talk.
            </Text>
          </View>

          <View style={styles.avatarRow}>
            <Avatar name={fullName || 'BridgeTalk User'} size={72} online />
            <View style={styles.avatarInfo}>
              <Text style={styles.previewName}>
                {fullName.trim() || 'Your Name'}
              </Text>
              <Text style={styles.previewHandle}>
                @{username.trim().toLowerCase() || 'username'}
              </Text>
            </View>
          </View>

          {error ? (
            <View style={styles.errorBox}>
              <Text style={styles.errorText}>{error}</Text>
            </View>
          ) : null}

          <View style={styles.form}>
            <InputField
              label="Full Name"
              value={fullName}
              onChangeText={setFullName}
              leftIcon="person-outline"
              placeholder="Your full name"
            />
            <InputField
              label="Username"
              value={username}
              onChangeText={setUsername}
              autoCapitalize="none"
              leftIcon="at-outline"
              placeholder="username"
            />
            <InputField
              label="Status Message"
              value={statusMessage}
              onChangeText={setStatusMessage}
              leftIcon="radio-outline"
              placeholder="Available for multilingual calls"
            />
            <InputField
              label="Short Bio"
              value={bio}
              onChangeText={setBio}
              multiline
              numberOfLines={3}
              leftIcon="document-text-outline"
              placeholder="City, role, or preferred call times"
              style={styles.bioInput}
            />
          </View>

          <Button
            label="Continue to Language Preferences"
            onPress={handleSave}
            loading={loading}
          />
        </ScrollView>
      </KeyboardAvoidingView>
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  content: {
    flexGrow: 1,
    paddingHorizontal: Spacing.lg,
    paddingVertical: Spacing.xl,
    gap: Spacing.lg,
  },
  stepHeader: {
    gap: Spacing.xxs + 2,
  },
  stepLabel: {
    ...Typography.caption,
    color: Colors.brandTeal,
    fontWeight: '700',
    letterSpacing: 1,
  },
  title: {
    ...Typography.display,
    color: Colors.textPrimary,
  },
  subtitle: {
    ...Typography.body,
    color: Colors.textSecondary,
  },
  avatarRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: Spacing.md,
    backgroundColor: Colors.surface,
    borderRadius: Radii.lg,
    borderWidth: 1,
    borderColor: Colors.border,
    padding: Spacing.md,
  },
  avatarInfo: {
    flex: 1,
    gap: 3,
  },
  previewName: {
    ...Typography.heading,
    color: Colors.textPrimary,
  },
  previewHandle: {
    ...Typography.body,
    color: Colors.textSecondary,
  },
  errorBox: {
    backgroundColor: Colors.dangerSoft,
    borderRadius: Radii.md,
    padding: Spacing.sm + 2,
    borderWidth: 1,
    borderColor: 'rgba(239, 68, 68, 0.35)',
  },
  errorText: {
    ...Typography.caption,
    color: '#FCA5A5',
  },
  form: {
    gap: Spacing.md,
  },
  bioInput: {
    minHeight: 72,
    textAlignVertical: 'top',
  },
});
