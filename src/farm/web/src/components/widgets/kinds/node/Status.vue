<script setup lang="ts">
import { computed } from 'vue';
import type { NodePublic } from '@/api/types.gen';
import BandwidthBlocks from '@/components/widgets/BandwidthBlocks.vue';
import StatusChip from '@/components/widgets/StatusChip.vue';
import WidgetStatusBar from '@/components/widgets/WidgetStatusBar.vue';
import WorkTimeGauge from '@/components/widgets/WorkTimeGauge.vue';
import {
  useDashboardLive,
  type DashboardTopic,
} from '@/composables/useDashboardLive';
import { connectivityMeta, nodeConnectivity } from '@/util/nodes';
import { firmwareVersionLabel } from '@/util/canTelemetry';
import { canBusUnavailableMessage } from '@/util/canBus';
import { formatUptimeSeconds, nodeHealthView, nodeLoad } from '@/util/nodeHealth';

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

const connectivityState = computed(() =>
  node.value ? nodeConnectivity(node.value.last_seen_at) : null,
);
const connectivity = computed(() =>
  connectivityState.value ? connectivityMeta(connectivityState.value) : null,
);
const connectivityTone = computed(() => {
  if (connectivityState.value === 'online') return 'success';
  if (connectivityState.value === 'offline') return 'danger';
  return 'neutral';
});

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

const trafficMessage = computed<{ label: string; tone: 'warning' | 'neutral' } | null>(() => {
  if (canUnavailable.value) return { label: canUnavailable.value, tone: 'warning' };
  if (statsError.value) return { label: 'CAN stats unavailable', tone: 'warning' };
  if (!stats.value) return { label: 'No CAN traffic', tone: 'neutral' };
  if (stats.value.stale) return { label: 'CAN stats stale', tone: 'warning' };
  return null;
});
const fpsLabel = computed(() =>
  stats.value ? `${stats.value.frames_per_second.toFixed(1)} fps` : '',
);
const health = computed(() => nodeHealthView(node.value));
const load = computed(() => {
  const current = health.value;
  if (current == null || current.loops == null || current.spikes == null) {
    return null;
  }
  return {
    loops: current.loops,
    spikes: current.spikes,
    ...nodeLoad(current.loops, current.spikes),
  };
});
const loadTitle = computed(() => {
  const current = load.value;
  if (current == null) return '';
  const suffix = current.saturated ? ' · spikes saturated' : '';
  return (
    `Load ${Math.round(current.percent)}% ` +
    `· throughput ${current.loops} loops/5 s ` +
    `· spike density ${Math.round(current.spikeDensityPercent)}% ` +
    `(${current.spikes}/${current.loops} loops)${suffix}`
  );
});
</script>

<template>
  <StatusChip v-if="!node">No node linked</StatusChip>
  <WidgetStatusBar v-else>
    <StatusChip
      :tone="connectivityTone"
      :dot="connectivityState === 'unknown'"
    >
      {{ connectivity?.label }}
    </StatusChip>
    <StatusChip>{{ firmwareVersionLabel(node) }}</StatusChip>
    <StatusChip
      v-if="health?.uptimeS != null"
      :title="`Uptime ${formatUptimeSeconds(health.uptimeS)}`"
    >
      Up {{ formatUptimeSeconds(health.uptimeS) }}
    </StatusChip>
    <span class="w-full sm:hidden" aria-hidden="true"></span>
    <StatusChip v-if="load" :title="loadTitle">
      Load
      <WorkTimeGauge :loops="load.loops" :spikes="load.spikes" />
    </StatusChip>
    <StatusChip v-if="trafficMessage" :tone="trafficMessage.tone">
      {{ trafficMessage.label }}
    </StatusChip>
    <template v-else>
      <StatusChip>
        <BandwidthBlocks :fps="stats?.frames_per_second ?? null" />
        {{ fpsLabel }}
      </StatusChip>
    </template>
  </WidgetStatusBar>
</template>
