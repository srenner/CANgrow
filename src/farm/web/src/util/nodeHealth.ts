import type { NodePublic } from '@/api/types.gen';

export interface NodeHealthFields {
  uptime_ms?: number | null;
  work_min_ms?: number | null;
  work_avg_ms?: number | null;
  work_max_ms?: number | null;
  work_flags?: number | null;
  health_reported_at?: number | null;
  work_history?: number[] | null;
}

export type NodeWithHealth = NodePublic & NodeHealthFields;

export interface NodeHealthView {
  uptimeMs: number | null;
  minMs: number | null;
  avgMs: number | null;
  maxMs: number | null;
  history: number[];
}

export function nodeHealthView(node: NodePublic | null | undefined): NodeHealthView | null {
  if (node == null) return null;
  const health = node as NodeWithHealth;
  const hasHealth =
    health.uptime_ms != null ||
    health.work_min_ms != null ||
    health.work_avg_ms != null ||
    health.work_max_ms != null;
  if (!hasHealth) return null;
  return {
    uptimeMs: health.uptime_ms ?? null,
    minMs: health.work_min_ms ?? null,
    avgMs: health.work_avg_ms ?? null,
    maxMs: health.work_max_ms ?? null,
    history: Array.isArray(health.work_history) ? health.work_history : [],
  };
}

export function formatUptime(ms: number): string {
  const totalSeconds = Math.max(0, Math.floor(ms / 1000));
  const days = Math.floor(totalSeconds / 86_400);
  const hours = Math.floor((totalSeconds % 86_400) / 3_600);
  const minutes = Math.floor((totalSeconds % 3_600) / 60);
  const seconds = totalSeconds % 60;
  if (days > 0) return `${days}d ${hours}h`;
  if (hours > 0) return `${hours}h ${minutes}m`;
  if (minutes > 0) return `${minutes}m ${seconds}s`;
  return `${seconds}s`;
}
