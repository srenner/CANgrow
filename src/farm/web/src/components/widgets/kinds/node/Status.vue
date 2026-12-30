<script setup lang="ts">
import { computed } from 'vue';
import type { NodePublic } from '@/api/types.gen';
import {
  useDashboardLive,
  type DashboardTopic,
} from '@/composables/useDashboardLive';
import { connectivityMeta, nodeConnectivity } from '@/util/nodes';
import { firmwareVersionLabel } from '@/util/canTelemetry';
import { canBusUnavailableMessage } from '@/util/canBus';

defineOptions({ name: 'NodeStatus' });

const props = defineProps<{
  node: NodePublic | null;
}>();

const topics = computed<DashboardTopic[]>(() =>
  props.node == null ? [] : ['nodes', 'can-node-stats', 'system-status'],
);
const { nodes, canNodeStats, errors, systemStatus } = useDashboardLive(topics);

const node = computed<NodePublic | null>(() => {
  const current = props.node;
  if (current == null) return null;
  return nodes.value?.find((item) => item.id === current.id) ?? current;
});

const connectivity = computed(() =>
  node.value
    ? connectivityMeta(nodeConnectivity(node.value.last_seen_at))
    : null,
);

const stats = computed(() =>
  node.value != null ? (canNodeStats.value.get(node.value.id) ?? null) : null,
);
const statsError = computed(() => errors.value['can-node-stats'] ?? null);
const canUnavailable = computed(() =>
  canBusUnavailableMessage(
    systemStatus.value,
    errors.value['system-status'] ?? null,
  ),
);

const trafficLabel = computed(() => {
  if (canUnavailable.value) return canUnavailable.value;
  if (statsError.value) return 'CAN stats unavailable';
  if (!stats.value) return 'No CAN traffic';
  if (stats.value.stale) return 'CAN stats stale';
  return `RX ${stats.value.rx_frames} · TX ${stats.value.tx_frames} · ${stats.value.frames_per_second.toFixed(1)} fps`;
});
</script>

<template>
  <span
    v-if="!node"
    class="text-xs text-gray-500 dark:text-gray-400"
  >
    No node linked
  </span>
  <div
    v-else
    class="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-gray-600 dark:text-gray-400"
  >
    <span
      class="inline-flex items-center rounded-full px-2 py-0.5 font-medium"
      :class="connectivity?.badgeClass"
    >
      {{ connectivity?.label }}
    </span>
    <span class="whitespace-nowrap"> CAN {{ node.node_id ?? '—' }} </span>
    <span class="whitespace-nowrap"> FW {{ firmwareVersionLabel(node) }} </span>
    <span class="whitespace-nowrap tabular-nums">
      {{ trafficLabel }}
    </span>
  </div>
</template>
