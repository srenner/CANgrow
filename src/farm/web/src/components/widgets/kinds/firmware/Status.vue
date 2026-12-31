<script setup lang="ts">
import { computed } from 'vue';
import StatusChip from '@/components/widgets/StatusChip.vue';
import WidgetStatusBar from '@/components/widgets/WidgetStatusBar.vue';
import { useDashboardLive } from '@/composables/useDashboardLive';

defineOptions({ name: 'FirmwareStatus' });

const { nodes } = useDashboardLive(['nodes']);
const nodeList = computed(() => nodes.value ?? []);

function compareVersions(a: string, b: string): number {
  const [ap = 0, as = 0] = a.split('.').map(Number);
  const [bp = 0, bs = 0] = b.split('.').map(Number);
  return ap - bp || as - bs;
}

function versionRange(nodeType: 'environment' | 'plant') {
  const versions = new Set<string>();
  for (const node of nodeList.value) {
    if (node.node_type !== nodeType || node.build_seq == null) continue;
    versions.add(`${node.protocol_version ?? '?'}.${node.build_seq}`);
  }
  if (versions.size === 0) return { min: null, max: null, mixed: false };
  const sorted = Array.from(versions).sort(compareVersions);
  const min = sorted[0]!;
  const max = sorted[sorted.length - 1]!;
  return { min, max, mixed: min !== max };
}

const environmentRange = computed(() => versionRange('environment'));
const plantRange = computed(() => versionRange('plant'));

function rangeLabel(range: { min: string | null; max: string | null }): string {
  if (range.min == null || range.max == null) return '—';
  return range.min === range.max ? `v${range.min}` : `v${range.min}–v${range.max}`;
}
</script>

<template>
  <WidgetStatusBar>
    <StatusChip :tone="environmentRange.mixed ? 'warning' : 'neutral'">
      Environment {{ rangeLabel(environmentRange) }}
    </StatusChip>
    <StatusChip :tone="plantRange.mixed ? 'warning' : 'neutral'">
      Plant {{ rangeLabel(plantRange) }}
    </StatusChip>
  </WidgetStatusBar>
</template>
