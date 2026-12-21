import React, { useEffect } from 'react';
import { Stack, useRouter, useSegments } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { Colors } from '../src/constants/tokens';
import { AuthProvider, useAuth } from '../src/context/AuthContext';
import { CallProvider } from '../src/context/CallContext';
import { ensureLiveKitGlobalsRegistered } from '../src/services/livekitInit';

ensureLiveKitGlobalsRegistered();

function RootNavigator() {
  const { user, isHydrating, hasSeenOnboarding } = useAuth();
  const segments = useSegments();
  const router = useRouter();

  useEffect(() => {
    if (isHydrating) return;

    const firstSegment = segments[0];
    const inAuthGroup = firstSegment === '(auth)';
    const inOnboardingGroup = firstSegment === '(onboarding)';

    if (!user) {
      if (!inAuthGroup) {
        router.replace(hasSeenOnboarding ? '/(auth)/login' : '/(auth)/onboarding');
      }
      return;
    }

    if (!user.onboarding_completed) {
      if (!inOnboardingGroup) {
        router.replace('/(onboarding)/profile-setup');
      }
      return;
    }

    if (inAuthGroup || !firstSegment) {
      router.replace('/(tabs)');
    }
  }, [hasSeenOnboarding, isHydrating, router, segments, user]);

  return (
    <Stack
      screenOptions={{
        headerShown: false,
        contentStyle: { backgroundColor: Colors.background },
        animation: 'fade',
      }}
    >
      <Stack.Screen name="index" />
      <Stack.Screen name="(auth)" />
      <Stack.Screen name="(onboarding)" />
      <Stack.Screen name="(tabs)" />
      <Stack.Screen
        name="contacts/[id]"
        options={{ animation: 'slide_from_right' }}
      />
      <Stack.Screen
        name="call/voice"
        options={{ presentation: 'fullScreenModal', animation: 'slide_from_bottom' }}
      />
      <Stack.Screen
        name="call/video"
        options={{ presentation: 'fullScreenModal', animation: 'slide_from_bottom' }}
      />
    </Stack>
  );
}

export default function RootLayout() {
  return (
    <SafeAreaProvider>
      <AuthProvider>
        <CallProvider>
          <StatusBar style="light" />
          <RootNavigator />
        </CallProvider>
      </AuthProvider>
    </SafeAreaProvider>
  );
}
