import type { SystemStatusPublic } from '@/api/types.gen';

export function canBusUnavailableMessage(
  status?: SystemStatusPublic | null,
  error?: string | null,
): string | null {
  if (error) {
    return 'No CAN channel — farm service unavailable.';
  }
  if (!status) return 'Checking farm service…';
  if (status.can_connected === true) return null;
  return status.online ? 'No CAN channel.' : 'No CAN channel — farm service offline.';
}
