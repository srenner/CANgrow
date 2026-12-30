import type { SystemStatusPublic } from '@/api/types.gen';

export type ServiceStatusTone = 'online' | 'offline' | 'checking';
export type ServiceTransport = 'mqtt' | 'http';

export interface ServiceStatusBadge {
  label: string;
  tone: ServiceStatusTone;
  transport: ServiceTransport | null;
}

export function getServiceStatusBadge(
  status?: SystemStatusPublic | null,
  error?: string | null,
): ServiceStatusBadge {
  if (error) {
    return { label: 'Farm offline', tone: 'offline', transport: null };
  }
  if (!status) {
    return { label: 'Farm checking…', tone: 'checking', transport: null };
  }
  const transport: ServiceTransport | null =
    status.mode === 'mqtt' ? 'mqtt' : status.mode === 'http' ? 'http' : null;
  if (status.online) {
    return {
      label: 'Farm online',
      tone: 'online',
      transport,
    };
  }
  if (status.can_connected === false) {
    return { label: 'Farm offline · CAN', tone: 'offline', transport };
  }
  return {
    label: 'Farm offline',
    tone: 'offline',
    transport,
  };
}
