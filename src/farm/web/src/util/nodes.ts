export type NodeTypeValue = 'environment' | 'plant' | 'unknown';
export type NodeStatusValue = 'discovered' | 'assigned';
export type NodeConnectivityValue = 'online' | 'offline' | 'unknown';

export interface NodeStatusMeta {
  label: string;
  badgeClass: string;
}

export interface NodeConnectivityMeta {
  label: string;
  badgeClass: string;
}

export const NODE_TYPES: NodeTypeValue[] = ['environment', 'plant'];
export const NODE_STATUSES: NodeStatusValue[] = ['discovered', 'assigned'];
export const NODE_OFFLINE_AFTER_MS = 5_000;

const STATUS_META: Record<NodeStatusValue, NodeStatusMeta> = {
  discovered: {
    label: 'Discovered',
    badgeClass: 'bg-amber-50 text-amber-800 dark:bg-amber-950/40 dark:text-amber-300',
  },
  assigned: {
    label: 'Assigned',
    badgeClass: 'bg-sky-50 text-sky-700 dark:bg-sky-950/40 dark:text-sky-300',
  },
};

const CONNECTIVITY_META: Record<NodeConnectivityValue, NodeConnectivityMeta> = {
  online: {
    label: 'Online',
    badgeClass: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300',
  },
  offline: {
    label: 'Offline',
    badgeClass: 'bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-300',
  },
  unknown: {
    label: 'Unknown',
    badgeClass: 'bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-300',
  },
};

export function isNodeStatus(value: string): value is NodeStatusValue {
  return (NODE_STATUSES as string[]).includes(value);
}

export function normalizeNodeType(value: string): NodeTypeValue {
  if (value === 'environment') return 'environment';
  if (value === 'unknown') return 'unknown';
  return 'plant';
}

export function normalizeNodeStatus(value: string): NodeStatusValue {
  // Older rows may still carry online/offline/faulted; those belonged to the
  // node's configured lifecycle, which is assigned now that connectivity is
  // derived from last_seen_at.
  return value === 'discovered' ? 'discovered' : 'assigned';
}

export function nodeStatusMeta(status: string): NodeStatusMeta {
  return STATUS_META[normalizeNodeStatus(status)];
}

export function nodeConnectivity(
  lastSeenAt: number | null | undefined,
  nowMs: number = Date.now(),
): NodeConnectivityValue {
  if (lastSeenAt == null || lastSeenAt <= 0) return 'unknown';
  return nowMs - lastSeenAt <= NODE_OFFLINE_AFTER_MS ? 'online' : 'offline';
}

export function connectivityMeta(connectivity: NodeConnectivityValue): NodeConnectivityMeta {
  return CONNECTIVITY_META[connectivity];
}

export function nodeTypeLabel(type: string): string {
  if (type === 'environment') return 'Environment Controller';
  if (type === 'plant') return 'Plant Monitor';
  if (type === 'unknown') return 'Starter / Unconfigured';
  return type;
}

export function parseNodeId(raw: string): { value: number | null; error: string | null } {
  const text = raw.trim();
  if (!text) return { value: null, error: null };
  const parsed = Number(text);
  if (!Number.isInteger(parsed) || parsed < 0 || parsed > 65535) {
    return {
      value: null,
      error: 'Node Id must be a whole number from 0 to 65535.',
    };
  }
  return { value: parsed, error: null };
}
