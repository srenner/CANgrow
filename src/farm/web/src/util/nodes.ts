export type NodeTypeValue = 'environment' | 'plant';
export type NodeStatusValue = 'discovered' | 'assigned' | 'online' | 'offline' | 'faulted';

export interface NodeStatusMeta {
  label: string;
  badgeClass: string;
}

export const NODE_TYPES: NodeTypeValue[] = ['environment', 'plant'];
export const NODE_STATUSES: NodeStatusValue[] = [
  'discovered',
  'assigned',
  'online',
  'offline',
  'faulted',
];

const STATUS_META: Record<string, NodeStatusMeta> = {
  discovered: {
    label: 'Discovered',
    badgeClass: 'bg-amber-50 text-amber-800 dark:bg-amber-950/40 dark:text-amber-300',
  },
  assigned: {
    label: 'Assigned',
    badgeClass: 'bg-sky-50 text-sky-700 dark:bg-sky-950/40 dark:text-sky-300',
  },
  online: {
    label: 'Online',
    badgeClass: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300',
  },
  offline: {
    label: 'Offline',
    badgeClass: 'bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-300',
  },
  faulted: {
    label: 'Faulted',
    badgeClass: 'bg-red-50 text-red-700 dark:bg-red-950/40 dark:text-red-300',
  },
};

export function isNodeStatus(value: string): value is NodeStatusValue {
  return (NODE_STATUSES as string[]).includes(value);
}

export function normalizeNodeType(value: string): NodeTypeValue {
  return value === 'environment' ? 'environment' : 'plant';
}

export function normalizeNodeStatus(value: string): NodeStatusValue {
  return isNodeStatus(value) ? value : 'discovered';
}

export function nodeStatusMeta(status: string): NodeStatusMeta {
  return (
    STATUS_META[status] ?? {
      label: status,
      badgeClass: 'bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-300',
    }
  );
}

export function nodeTypeLabel(type: string): string {
  if (type === 'environment') return 'Environment Controller';
  if (type === 'plant') return 'Plant Monitor';
  return type;
}

export function parseCanNodeId(raw: string): { value: number | null; error: string | null } {
  const text = raw.trim();
  if (!text) return { value: null, error: null };
  const parsed = Number(text);
  if (!Number.isInteger(parsed) || parsed < 0 || parsed > 65535) {
    return {
      value: null,
      error: 'CAN node ID must be a whole number from 0 to 65535.',
    };
  }
  return { value: parsed, error: null };
}
