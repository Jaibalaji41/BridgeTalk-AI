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
import { ScreenContainer } from '../../src/components/ScreenContainer';
import { Colors, Radii, Spacing, Typography } from '../../src/constants/tokens';
import { useAuth } from '../../src/context/AuthContext';
import { API_BASE_URL, ApiError } from '../../src/services/api';

export default function LoginScreen() {
  const [email, setEmail] = useState(__DEV__ ? 'ananya@bridgetalk.ai' : '');
  const [password, setPassword] = useState(__DEV__ ? 'BridgeTalk123!' : '');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const router = useRouter();
  const { login, enterPreviewMode } = useAuth();
  const allowDevPreview =
    __DEV__ || process.env.EXPO_PUBLIC_ENABLE_DEMO_PREVIEW === 'true';

  const handleLogin = async () => {
    setError(null);
    if (!email.trim() || !password) {
      setError('Please enter your email and password.');
      return;
    }

    setLoading(true);
    try {
      await login(email.trim(), password);
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.detail);
      } else {
        setError(
          `Unable to reach BridgeTalk backend at ${API_BASE_URL}. Verify FastAPI is running and EXPO_PUBLIC_API_URL matches your server.`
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
          <BrandMark size="md" showTagline />

          <View style={styles.headerBlock}>
            <Text style={styles.title}>Welcome back</Text>
            <Text style={styles.subtitle}>
              Sign in to access your contacts, language bridge preferences, and
              call history.
            </Text>
          </View>

          {error ? (
            <View style={styles.errorBox}>
              <Text style={styles.errorText}>{error}</Text>
            </View>
          ) : null}

          <View style={styles.form}>
            <InputField
              label="Email Address"
              value={email}
              onChangeText={setEmail}
              keyboardType="email-address"
              autoCapitalize="none"
              autoComplete="email"
              leftIcon="mail-outline"
              placeholder="you@bridgetalk.ai"
            />
            <InputField
              label="Password"
              value={password}
              onChangeText={setPassword}
              isPassword
              leftIcon="lock-closed-outline"
              placeholder="Enter your password"
            />
          </View>

          <View style={styles.actions}>
            <Button label="Sign In" onPress={handleLogin} loading={loading} />
            {allowDevPreview ? (
              <Button
                label="Use Dev Sample Workspace"
                variant="secondary"
                onPress={() => {
                  enterPreviewMode();
                  router.replace('/(tabs)');
                }}
              />
            ) : null}
          </View>

          <View style={styles.footerRow}>
            <Text style={styles.footerMuted}>New to BridgeTalk AI?</Text>
            <Pressable onPress={() => router.push('/(auth)/register')}>
              <Text style={styles.footerLink}>Create an account</Text>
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
    marginTop: Spacing.sm,
  },
  title: {
    ...Typography.display,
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
    lineHeight: 18,
  },
  form: {
    gap: Spacing.md,
  },
  actions: {
    gap: Spacing.sm,
    marginTop: Spacing.xs,
  },
  footerRow: {
    flexDirection: 'row',
    justifyContent: 'center',
    gap: 6,
    marginTop: Spacing.sm,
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
