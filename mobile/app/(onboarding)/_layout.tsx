import React from 'react';
import { Stack } from 'expo-router';

import { Colors } from '../../src/constants/tokens';

export default function OnboardingLayout() {
  return (
    <Stack
      screenOptions={{
        headerShown: false,
        contentStyle: { backgroundColor: Colors.background },
      }}
    >
      <Stack.Screen name="profile-setup" />
      <Stack.Screen name="language-preferences" />
    </Stack>
  );
}
