<script setup lang="ts">
import { computed } from 'vue';
import StatusChip from '@/components/widgets/StatusChip.vue';
import WidgetStatusBar from '@/components/widgets/WidgetStatusBar.vue';
import { useDashboardLive } from '@/composables/useDashboardLive';

defineOptions({ name: 'FirmwareStatus' });

const { nodes } = useDashboardLive(['nodes']);
const nodeList = computed(() => nodes.value ?? []);

function versionRange(nodeType: 'environment' | 'plant') {
  const versions = new Set<number>();
  for (const node of nodeList.value) {
    if (node.node_type !== nodeType || node.firmware_version == null) continue;
    versions.add(node.firmware_version);
  }
  if (versions.size === 0) return { min: null, max: null, mixed: false };
  const sorted = Array.from(versions).sort((a, b) => a - b);
  const min = sorted[0]!;
  const max = sorted[sorted.length - 1]!;
  return { min, max, mixed: min !== max };
}

const environmentRange = computed(() => versionRange('environment'));
const plantRange = computed(() => versionRange('plant'));

function rangeLabel(range: { min: number | null; max: number | null }): string {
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
