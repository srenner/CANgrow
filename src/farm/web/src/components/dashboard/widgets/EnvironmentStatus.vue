<script setup lang="ts">
import { computed } from 'vue';
import type { EnvironmentPublic } from '@/api/types.gen';
import RangeBar from '@/components/RangeBar.vue';
import { useDashboardLive, type DashboardTopic } from '@/composables/useDashboardLive';
import { buildEnvironmentContents } from '@/util/environmentContents';
import { connectivityMeta, nodeConnectivity } from '@/util/nodes';

defineOptions({ name: 'EnvironmentStatus' });

const props = defineProps<{
  environment: EnvironmentPublic;
}>();

const topics = computed<DashboardTopic[]>(() => [
  'snapshots',
  'nodes',
  'crops',
  'plants',
  `schedule:${props.environment.id}`,
]);

const { snapshots, nodes, crops, plants, schedules, errors } =
  useDashboardLive(topics);

const snapshot = computed(() => snapshots.value.get(props.environment.id));
const node = computed(() => {
  if (props.environment.node_id == null) return null;
  return nodes.value?.find((item) => item.id === props.environment.node_id) ?? null;
});
const plantCount = computed(() => {
  const contents = buildEnvironmentContents(
    [props.environment],
    crops.value ?? [],
    plants.value ?? [],
  );
  return contents.get(props.environment.id)?.plants.length ?? 0;
});
const schedule = computed(() => schedules.value.get(props.environment.id) ?? null);
const activeTargets = computed(() => schedule.value?.active ?? null);
const liveError = computed(
  () =>
    errors.value.snapshots ??
    errors.value.nodes ??
    errors.value[`schedule:${props.environment.id}`] ??
    null,
);
const connectivity = computed(() => nodeConnectivity(node.value?.last_seen_at ?? null));
const connectivityLabel = computed(() => connectivityMeta(connectivity.value).label);
const connectivityDotClass = computed(() => {
  if (connectivity.value === 'online') return 'bg-emerald-500';
  if (connectivity.value === 'offline') return 'bg-red-500';
  return 'bg-gray-400';
});

function formatMeasurement(value: number | null | undefined, unit: string): string {
  return value == null ? '—' : `${value.toFixed(1)} ${unit}`;
}

function expectedRange(
  target: number | null | undefined,
  tolerance: number | null | undefined,
): { min: number; max: number } | null {
  if (target == null || tolerance == null) return null;
  return { min: target - tolerance, max: target + tolerance };
}

const temperatureRange = computed(() =>
  expectedRange(
    activeTargets.value?.target_temperature,
    activeTargets.value?.temperature_tolerance,
  ),
);

const humidityRange = computed(() =>
  expectedRange(
    activeTargets.value?.target_humidity,
    activeTargets.value?.humidity_tolerance,
  ),
);

function statusDotClass(value: boolean | null | undefined, onClass: string): string {
  return value ? onClass : 'bg-gray-300 dark:bg-gray-600';
}
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
    <span class="inline-flex items-center gap-1.5 whitespace-nowrap">
      <span class="size-2 rounded-full" :class="connectivityDotClass" aria-hidden="true"></span>
      <span class="font-medium text-gray-900 dark:text-gray-100">{{ connectivityLabel }}</span>
    </span>
    <span class="inline-flex items-center gap-1.5">
      <span class="text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">Temp</span>
      <span class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
        {{ formatMeasurement(snapshot?.temperature, '°C') }}
      </span>
      <RangeBar
        v-if="temperatureRange"
        :range="temperatureRange"
        :value="snapshot?.temperature"
        unit="°C"
      />
    </span>
    <span class="inline-flex items-center gap-1.5">
      <span class="text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">Humid</span>
      <span class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
        {{ formatMeasurement(snapshot?.humidity, '%') }}
      </span>
      <RangeBar
        v-if="humidityRange"
        :range="humidityRange"
        :value="snapshot?.humidity"
        unit="%"
      />
    </span>
    <span class="inline-flex items-center gap-1.5">
      <span class="text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">Light</span>
      <span class="inline-flex items-center gap-1.5 font-semibold text-gray-900 dark:text-gray-100">
        <span class="size-2 rounded-full" :class="statusDotClass(snapshot?.light_status, 'bg-amber-400')" aria-hidden="true"></span>
        {{ snapshot?.light_status == null ? '—' : snapshot.light_status ? 'On' : 'Off' }}
      </span>
    </span>
    <span class="inline-flex items-center gap-1.5">
      <span class="text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">Heat</span>
      <span class="inline-flex items-center gap-1.5 font-semibold text-gray-900 dark:text-gray-100">
        <span class="size-2 rounded-full" :class="statusDotClass(snapshot?.heat_status, 'bg-orange-500')" aria-hidden="true"></span>
        {{ snapshot?.heat_status == null ? '—' : snapshot.heat_status ? 'On' : 'Off' }}
      </span>
    </span>
    <span v-if="plantCount" class="text-xs text-gray-500 dark:text-gray-400">
      {{ plantCount }} {{ plantCount === 1 ? 'plant' : 'plants' }}
    </span>
    <span v-if="liveError" class="text-xs text-amber-700 dark:text-amber-400">{{ liveError }}</span>
  </div>
</template>
