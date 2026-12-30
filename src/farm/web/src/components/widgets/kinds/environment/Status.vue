<script setup lang="ts">
import { computed } from 'vue';
import type { EnvironmentPublic } from '@/api/types.gen';
import StatusChip from '@/components/widgets/StatusChip.vue';
import WidgetStatusBar from '@/components/widgets/WidgetStatusBar.vue';
import { useDashboardLive } from '@/composables/useDashboardLive';
import { buildEnvironmentContents } from '@/util/environmentContents';
import { connectivityMeta, nodeConnectivity } from '@/util/nodes';

defineOptions({ name: 'EnvironmentStatus' });

const props = defineProps<{
  environment: EnvironmentPublic;
}>();

const { snapshots, nodes, crops, plants, errors } = useDashboardLive([
  'snapshots',
  'nodes',
  'crops',
  'plants',
]);

const snapshot = computed(() => snapshots.value.get(props.environment.id) ?? null);
const node = computed(() =>
  props.environment.node_id == null
    ? null
    : (nodes.value?.find((item) => item.id === props.environment.node_id) ?? null),
);
const plantCount = computed(
  () =>
    buildEnvironmentContents(
      [props.environment],
      crops.value ?? [],
      plants.value ?? [],
    ).get(props.environment.id)?.plants.length ?? 0,
);
const liveError = computed(
  () => errors.value.snapshots ?? errors.value.nodes ?? null,
);
const connectivity = computed(() => nodeConnectivity(node.value?.last_seen_at ?? null));
const connectivityLabel = computed(() => connectivityMeta(connectivity.value).label);
const connectivityTone = computed(() => {
  if (connectivity.value === 'online') return 'success';
  if (connectivity.value === 'offline') return 'danger';
  return 'neutral';
});

function formatMeasurement(value: number | null | undefined, unit: string): string {
  return value == null ? '—' : `${value.toFixed(1)} ${unit}`;
}

function statusEmojiClass(value: boolean | null | undefined): string {
  return value ? '' : 'opacity-40 grayscale';
}
</script>

<template>
  <WidgetStatusBar>
    <StatusChip
      :tone="connectivityTone"
      :dot="connectivity === 'unknown'"
    >
      {{ connectivityLabel }}
    </StatusChip>
    <StatusChip>
      <template #icons>
        <span aria-hidden="true">🌡️</span>
      </template>
      Air {{ formatMeasurement(snapshot?.temperature, '°C') }}
    </StatusChip>
    <StatusChip>
      <template #icons>
        <span aria-hidden="true">💧</span>
      </template>
      Humid {{ formatMeasurement(snapshot?.humidity, '%') }}
    </StatusChip>
    <StatusChip>
      <template #icons>
        <span :class="statusEmojiClass(snapshot?.light_status)" aria-hidden="true">💡</span>
      </template>
      Light {{ snapshot?.light_status == null ? '—' : snapshot.light_status ? 'On' : 'Off' }}
    </StatusChip>
    <StatusChip>
      <template #icons>
        <span :class="statusEmojiClass(snapshot?.heat_status)" aria-hidden="true">🔥</span>
      </template>
      Heat {{ snapshot?.heat_status == null ? '—' : snapshot.heat_status ? 'On' : 'Off' }}
    </StatusChip>
    <StatusChip v-if="plantCount">
      <template #icons>
        <span aria-hidden="true">🌱</span>
      </template>
      {{ plantCount }} {{ plantCount === 1 ? 'plant' : 'plants' }}
    </StatusChip>
    <StatusChip v-if="liveError" tone="warning">{{ liveError }}</StatusChip>
  </WidgetStatusBar>
</template>
