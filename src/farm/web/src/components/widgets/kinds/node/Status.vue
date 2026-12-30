<script setup lang="ts">
import { computed } from 'vue';
import type { NodeStatusData } from '@/components/widgets/data/types';
import { connectivityMeta, nodeConnectivity } from '@/util/nodes';
import { firmwareVersionLabel } from '@/util/canTelemetry';

defineOptions({ name: 'NodeStatus' });

const props = defineProps<{
  data: NodeStatusData;
}>();

const node = computed(() => props.data.node);

const connectivity = computed(() =>
  node.value ? connectivityMeta(nodeConnectivity(node.value.last_seen_at)) : null,
);

const trafficLabel = computed(() => {
  if (props.data.canUnavailable) return props.data.canUnavailable;
  if (props.data.statsError) return 'CAN stats unavailable';
  if (!props.data.stats) return 'No CAN traffic';
  if (props.data.stats.stale) return 'CAN stats stale';
  return `RX ${props.data.stats.rx_frames} · TX ${props.data.stats.tx_frames} · ${props.data.stats.frames_per_second.toFixed(1)} fps`;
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
