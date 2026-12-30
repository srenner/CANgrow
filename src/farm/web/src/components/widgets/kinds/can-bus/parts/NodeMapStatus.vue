<script setup lang="ts">
import { computed } from 'vue';
import StatusChip from '@/components/widgets/StatusChip.vue';
import { useDashboardLive } from '@/composables/useDashboardLive';
import { nodeConnectivity } from '@/util/nodes';

defineOptions({ name: 'NodeMapStatus' });

const { nodes, errors } = useDashboardLive(['nodes']);

const activeNodes = computed(() => (nodes.value ?? []).filter((node) => node.is_active));

const onlineCount = computed(
  () => activeNodes.value.filter((node) => nodeConnectivity(node.last_seen_at) === 'online').length,
);

const nodeSummary = computed(() => {
  const total = activeNodes.value.length;
  const nodesLabel = `${total} ${total === 1 ? 'node' : 'nodes'}`;
  const onlineLabel =
    total > 0 && onlineCount.value === total ? 'all online' : `${onlineCount.value} online`;
  return `${nodesLabel} · ${onlineLabel}`;
});

const nodeTone = computed(() => {
  const total = activeNodes.value.length;
  if (total === 0) return 'neutral';
  if (onlineCount.value === total) return 'success';
  if (onlineCount.value === 0) return 'danger';
  return 'warning';
});

const discoveredCount = computed(
  () => activeNodes.value.filter((node) => node.status === 'discovered').length,
);

const liveError = computed(() => errors.value.nodes ?? null);
</script>

<template>
  <div class="contents">
    <StatusChip :tone="nodeTone">{{ nodeSummary }}</StatusChip>
    <StatusChip v-if="discoveredCount" tone="warning">
      {{ discoveredCount }} discovered
    </StatusChip>
    <StatusChip v-if="nodes !== null && !activeNodes.length">
      No active nodes yet
    </StatusChip>
    <StatusChip v-if="liveError" tone="warning">{{ liveError }}</StatusChip>
  </div>
</template>
