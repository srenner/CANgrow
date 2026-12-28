import type { SystemStatusPublic } from '@/api/types.gen';

export type ServiceStatusTone = 'online' | 'offline' | 'checking';

export interface ServiceStatusBadge {
  label: string;
  tone: ServiceStatusTone;
}

export function getServiceStatusBadge(
  status?: SystemStatusPublic | null,
  error?: string | null,
): ServiceStatusBadge {
  if (error) {
    return { label: 'Offline', tone: 'offline' };
  }
  if (!status) {
    return { label: 'Checking…', tone: 'checking' };
  }
  const mode = status.mode === 'mqtt' ? 'MQTT' : status.mode === 'http' ? 'HTTP' : '';
  if (status.online) {
    return {
      label: mode ? `Online · ${mode}` : 'Online',
      tone: 'online',
    };
  }
  if (status.can_connected === false) {
    return { label: 'Offline · CAN', tone: 'offline' };
  }
  return {
    label: mode ? `Offline · ${mode}` : 'Offline',
    tone: 'offline',
  };
}
