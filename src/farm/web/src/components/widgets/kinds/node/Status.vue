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
import { formatUptimeSeconds, nodeHealthView, spikeDensity } from '@/util/nodeHealth';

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
const rxTxLabel = computed(() =>
  stats.value ? `RX ${stats.value.rx_frames} · TX ${stats.value.tx_frames}` : '',
);
const fpsLabel = computed(() =>
  stats.value ? `${stats.value.frames_per_second.toFixed(1)} fps` : '',
);
const health = computed(() => nodeHealthView(node.value));
const cpu = computed(() => {
  const current = health.value;
  if (current == null || current.loops == null || current.spikes == null) {
    return null;
  }
  return {
    loops: current.loops,
    spikes: current.spikes,
    ...spikeDensity(current.loops, current.spikes),
  };
});
const cpuTitle = computed(() => {
  const current = cpu.value;
  if (current == null) return '';
  const suffix = current.saturated ? ' · saturated' : '';
  return (
    `Load spike density: ${Math.round(current.percent)}% ` +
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
    <StatusChip v-if="cpu" :title="cpuTitle">
      Load
      <WorkTimeGauge :loops="cpu.loops" :spikes="cpu.spikes" />
    </StatusChip>
    <StatusChip v-if="trafficMessage" :tone="trafficMessage.tone">
      {{ trafficMessage.label }}
    </StatusChip>
    <template v-else>
      <StatusChip>{{ rxTxLabel }}</StatusChip>
      <StatusChip>
        <BandwidthBlocks :fps="stats?.frames_per_second ?? null" />
        {{ fpsLabel }}
      </StatusChip>
    </template>
  </WidgetStatusBar>
</template>
