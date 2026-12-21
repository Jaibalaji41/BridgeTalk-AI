import { useCallback, useState } from 'react';

import {
  CallPermissionResult,
  openSystemAppSettings,
  requestCallPermissions,
} from '../services/callPermissions';
import { CallType } from '../types/domain';

export function useCallPermissions() {
  const [lastResult, setLastResult] = useState<CallPermissionResult | null>(null);
  const [checking, setChecking] = useState(false);

  const ensurePermissions = useCallback(
    async (callType: CallType): Promise<CallPermissionResult> => {
      setChecking(true);
      try {
        const result = await requestCallPermissions(callType);
        setLastResult(result);
        return result;
      } finally {
        setChecking(false);
      }
    },
    []
  );

  return {
    lastResult,
    checking,
    ensurePermissions,
    openSettings: openSystemAppSettings,
  };
}
