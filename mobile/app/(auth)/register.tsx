import React, { useState } from 'react';
import {
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { useRouter } from 'expo-router';

import { BrandMark } from '../../src/components/BrandMark';
import { Button } from '../../src/components/Button';
import { InputField } from '../../src/components/InputField';
import { LanguageSelector } from '../../src/components/LanguageSelector';
import { ScreenContainer } from '../../src/components/ScreenContainer';
import { Colors, Radii, Spacing, Typography } from '../../src/constants/tokens';
import { useAuth } from '../../src/context/AuthContext';
import { API_BASE_URL, ApiError } from '../../src/services/api';
import { SupportedLanguageCode } from '../../src/types/domain';

export default function RegisterScreen() {
  const [fullName, setFullName] = useState('');
  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [spokenLanguage, setSpokenLanguage] =
    useState<SupportedLanguageCode>('en');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const router = useRouter();
  const { register } = useAuth();

  const handleRegister = async () => {
    setError(null);
    if (!fullName.trim() || !username.trim() || !email.trim() || password.length < 8) {
      setError('Complete all fields (password must be at least 8 characters).');
      return;
    }

    setLoading(true);
    try {
      await register({
        full_name: fullName.trim(),
        username: username.trim().toLowerCase(),
        email: email.trim().toLowerCase(),
        password,
        spoken_language_code: spokenLanguage,
      });
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.detail);
      } else {
        setError(
          `Unable to connect to the BridgeTalk backend at ${API_BASE_URL}. Verify EXPO_PUBLIC_API_URL and backend availability.`
        );
      }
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
          <BrandMark size="sm" />

          <View style={styles.headerBlock}>
            <Text style={styles.title}>Create your account</Text>
            <Text style={styles.subtitle}>
              Set up your identity and primary spoken language to begin.
            </Text>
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
              placeholder="e.g., Meera Krishnan"
            />
            <InputField
              label="Username"
              value={username}
              onChangeText={setUsername}
              autoCapitalize="none"
              leftIcon="at-outline"
              placeholder="meera_k"
            />
            <InputField
              label="Email Address"
              value={email}
              onChangeText={setEmail}
              keyboardType="email-address"
              autoCapitalize="none"
              leftIcon="mail-outline"
              placeholder="meera@example.com"
            />
            <InputField
              label="Password"
              value={password}
              onChangeText={setPassword}
              isPassword
              leftIcon="lock-closed-outline"
              placeholder="Minimum 8 characters"
            />
          </View>

          <View style={styles.langSection}>
            <Text style={styles.sectionLabel}>Primary Spoken Language</Text>
            <LanguageSelector
              selectedCode={spokenLanguage}
              onSelect={setSpokenLanguage}
            />
          </View>

          <Button
            label="Create Account & Continue"
            onPress={handleRegister}
            loading={loading}
          />

          <View style={styles.footerRow}>
            <Text style={styles.footerMuted}>Already have an account?</Text>
            <Pressable onPress={() => router.replace('/(auth)/login')}>
              <Text style={styles.footerLink}>Sign in</Text>
            </Pressable>
          </View>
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
  headerBlock: {
    gap: Spacing.xs,
  },
  title: {
    ...Typography.title,
    color: Colors.textPrimary,
  },
  subtitle: {
    ...Typography.body,
    color: Colors.textSecondary,
  },
  errorBox: {
    backgroundColor: Colors.dangerSoft,
    borderWidth: 1,
    borderColor: 'rgba(239, 68, 68, 0.35)',
    borderRadius: Radii.md,
    padding: Spacing.sm + 2,
  },
  errorText: {
    ...Typography.caption,
    color: '#FCA5A5',
  },
  form: {
    gap: Spacing.md,
  },
  langSection: {
    gap: Spacing.sm,
  },
  sectionLabel: {
    ...Typography.label,
    color: Colors.textSecondary,
  },
  footerRow: {
    flexDirection: 'row',
    justifyContent: 'center',
    gap: 6,
    paddingBottom: Spacing.md,
  },
  footerMuted: {
    ...Typography.body,
    color: Colors.textSecondary,
  },
  footerLink: {
    ...Typography.bodyMedium,
    color: Colors.brandSecondary,
    fontWeight: '600',
  },
});
