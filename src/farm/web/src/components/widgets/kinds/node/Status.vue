<script setup lang="ts">
import { computed } from 'vue';
import { CpuChipIcon } from '@heroicons/vue/24/outline';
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
import { formatUptime, nodeHealthView } from '@/util/nodeHealth';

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
const work = computed(() => {
  const current = health.value;
  if (
    current == null ||
    current.minMs == null ||
    current.avgMs == null ||
    current.maxMs == null
  ) {
    return null;
  }
  return {
    minMs: current.minMs,
    avgMs: current.avgMs,
    maxMs: current.maxMs,
    history: current.history,
  };
});
const workTitle = computed(() => {
  const current = work.value;
  if (current == null) return '';
  return `Work per loop: min ${current.minMs} ms, avg ${current.avgMs} ms, max ${current.maxMs} ms`;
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
    <StatusChip
      :aria-label="`CAN node ${node.node_id ?? 'unknown'}`"
      :title="`CAN node ${node.node_id ?? '—'}`"
    >
      <template #icons>
        <CpuChipIcon class="size-4 shrink-0" aria-hidden="true" />
      </template>
      {{ node.node_id ?? '—' }}
    </StatusChip>
    <StatusChip>FW {{ firmwareVersionLabel(node) }}</StatusChip>
    <StatusChip
      v-if="health?.uptimeMs != null"
      :title="`Uptime ${formatUptime(health.uptimeMs)}`"
    >
      Up {{ formatUptime(health.uptimeMs) }}
    </StatusChip>
    <StatusChip v-if="work" :title="workTitle">
      <WorkTimeGauge
        :min-ms="work.minMs"
        :avg-ms="work.avgMs"
        :max-ms="work.maxMs"
        :history="work.history"
      />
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
