import type { NodePublic } from '@/api/types.gen';

export interface NodeHealthFields {
  uptime_s?: number | null;
  loops?: number | null;
  spikes?: number | null;
  flags?: number | null;
  diag_reported_at?: number | null;
}

export type NodeWithHealth = NodePublic & NodeHealthFields;

export interface NodeHealthView {
  uptimeS: number | null;
  loops: number | null;
  spikes: number | null;
  flags: number | null;
}

export const MAX_LOOPS_PER_5S = 250;

export interface SpikeDensity {
  percent: number;
  saturated: boolean;
}

export interface NodeLoad extends SpikeDensity {
  throughputDeficitPercent: number;
  spikeDensityPercent: number;
}

export function nodeHealthView(node: NodePublic | null | undefined): NodeHealthView | null {
  if (node == null) return null;
  const health = node as NodeWithHealth;
  const hasHealth =
    health.uptime_s != null ||
    health.loops != null ||
    health.spikes != null ||
    health.diag_reported_at != null;
  if (!hasHealth) return null;
  return {
    uptimeS: health.uptime_s ?? null,
    loops: health.loops ?? null,
    spikes: health.spikes ?? null,
    flags: health.flags ?? null,
  };
}

export function spikeDensity(
  loops: number | null,
  spikes: number | null,
): SpikeDensity {
  if (spikes != null && spikes >= 255) {
    return { percent: 100, saturated: true };
  }
  if (loops == null || loops <= 0 || spikes == null) {
    return { percent: 0, saturated: false };
  }
  const percent = Math.max(0, Math.min(100, (spikes / loops) * 100));
  return { percent, saturated: false };
}

export function nodeLoad(
  loops: number | null,
  spikes: number | null,
): NodeLoad {
  const density = spikeDensity(loops, spikes);
  const throughputDeficitPercent =
    loops == null
      ? 0
      : Math.max(
          0,
          Math.min(100, (1 - loops / MAX_LOOPS_PER_5S) * 100),
        );
  return {
    percent: Math.min(100, throughputDeficitPercent + density.percent),
    saturated: density.saturated,
    throughputDeficitPercent,
    spikeDensityPercent: density.percent,
  };
}

export function formatUptimeSeconds(seconds: number): string {
  const totalSeconds = Math.max(0, Math.floor(seconds));
  const days = Math.floor(totalSeconds / 86_400);
  const hours = Math.floor((totalSeconds % 86_400) / 3_600);
  const minutes = Math.floor((totalSeconds % 3_600) / 60);
  const secs = totalSeconds % 60;
  if (days > 0) return `${days}d ${hours}h`;
  if (hours > 0) return `${hours}h ${minutes}m`;
  if (minutes > 0) return `${minutes}m ${secs}s`;
  return `${secs}s`;
}
