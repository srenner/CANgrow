<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import { RouterLink } from 'vue-router';
import type { EnvironmentPublic, PlantPublic } from '@/api/types.gen';
import EnvironmentCard from '@/components/EnvironmentCard.vue';
import LightScheduleBar from '@/components/LightScheduleBar.vue';
import NodeTypeIcon from '@/components/NodeTypeIcon.vue';
import {
  useDashboardLive,
  type DashboardTopic,
} from '@/composables/useDashboardLive';
import { buildEnvironmentContents } from '@/util/environmentContents';
import { connectivityMeta, nodeConnectivity, type NodeConnectivityValue } from '@/util/nodes';
import type { PlantLiveReading } from '@/util/plantReadings';

defineOptions({ name: 'EnvironmentFullView' });

const props = defineProps<{
  environment: EnvironmentPublic;
}>();

const topics = computed<DashboardTopic[]>(() => [
  'crops',
  'plants',
  'nodes',
  'plant-snapshots',
  `schedule:${props.environment.id}`,
]);

const { crops, plants, nodes, plantSnapshots, schedules, errors } =
  useDashboardLive(topics);

const contents = computed(() => {
  const map = buildEnvironmentContents(
    [props.environment],
    crops.value ?? [],
    plants.value ?? [],
  );
  return map.get(props.environment.id);
});

const environmentPlants = computed(() => contents.value?.plants ?? []);

const schedule = computed(() => schedules.value.get(props.environment.id) ?? null);

const todayLightBands = computed(() => {
  const activeSchedule = schedule.value;
  const day = activeSchedule?.active?.day;
  if (!activeSchedule || day == null) return [];
  return (activeSchedule.bands ?? []).filter(
    (band) => band.kind === 'light' && band.day === day,
  );
});

const fullError = computed(
  () =>
    errors.value.crops ??
    errors.value.plants ??
    errors.value.nodes ??
    errors.value['plant-snapshots'] ??
    errors.value[`schedule:${props.environment.id}`] ??
    null,
);

const nowMs = ref(Date.now());
let nowTimer: ReturnType<typeof setInterval> | null = null;

onMounted(() => {
  nowTimer = setInterval(() => {
    nowMs.value = Date.now();
  }, 1000);
});

onBeforeUnmount(() => {
  if (nowTimer !== null) {
    clearInterval(nowTimer);
    nowTimer = null;
  }
});

function nodeForPlant(plant: PlantPublic) {
  if (plant.node_id == null) return null;
  return (nodes.value ?? []).find((node) => node.id === plant.node_id) ?? null;
}

function plantConnectivity(plant: PlantPublic): NodeConnectivityValue {
  const node = nodeForPlant(plant);
  return nodeConnectivity(node?.last_seen_at ?? null, nowMs.value);
}

function plantStatusLabel(plant: PlantPublic): string {
  return connectivityMeta(plantConnectivity(plant)).label;
}

function readingFor(plant: PlantPublic): PlantLiveReading | null {
  return plantSnapshots.value.get(plant.id) ?? null;
}

function formatMoisture(plant: PlantPublic): string {
  const reading = readingFor(plant);
  if (
    !reading ||
    reading.sensor_fault ||
    reading.soil_moisture_percent == null
  ) {
    return '—';
  }
  return `${reading.soil_moisture_percent.toFixed(0)}%`;
}

function formatTemperature(plant: PlantPublic): string {
  const reading = readingFor(plant);
  if (
    !reading ||
    reading.sensor_fault ||
    reading.soil_temperature == null
  ) {
    return '—';
  }
  return `${Math.round(reading.soil_temperature)} °C`;
}
</script>

<template>
  <div class="pt-4">
    <p v-if="fullError" class="mb-2 text-xs text-amber-700 dark:text-amber-400">
      {{ fullError }}
    </p>
    <div v-if="todayLightBands.length" class="mb-3 w-full">
      <LightScheduleBar
        :bands="todayLightBands"
        :now-minute="schedule?.active?.minute ?? null"
        :label="`${environment.name} 24-hour light schedule`"
        show-axis
        compact
      />
    </div>
    <EnvironmentCard
      embedded
      :env="environment"
    >
      <template #contents>
        <div
          v-if="environmentPlants.length"
          class="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4"
        >
          <RouterLink
            v-for="plant in environmentPlants"
            :key="plant.id"
            :to="`/plant/${plant.id}`"
            :title="`${plant.name} · ${plantStatusLabel(plant)}`"
            :aria-label="`Open ${plant.name}, ${plantStatusLabel(plant)}`"
            class="flex min-w-0 flex-col items-center justify-center gap-1 rounded-md border border-gray-200 bg-gray-50 p-1 transition hover:border-emerald-300 hover:bg-emerald-50/60 dark:border-gray-800 dark:bg-gray-800/60 dark:hover:border-emerald-700 dark:hover:bg-emerald-950/30"
          >
            <span class="flex w-full min-w-0 items-center gap-2">
              <NodeTypeIcon
                node-type="plant"
                :connectivity="plantConnectivity(plant)"
              />
              <span class="min-w-0 flex-1 line-clamp-2 text-left text-sm leading-tight font-semibold text-gray-900 dark:text-gray-100">
                {{ plant.name }}
              </span>
            </span>
            <span class="grid w-full grid-cols-2 gap-1">
              <span class="flex flex-col items-center rounded bg-white/60 px-1 py-0.5 dark:bg-gray-900/40">
                <span class="text-[10px] leading-tight font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">
                  Moisture
                </span>
                <span class="text-base leading-tight font-semibold tabular-nums text-gray-900 dark:text-gray-100">
                  {{ formatMoisture(plant) }}
                </span>
              </span>
              <span class="flex flex-col items-center rounded bg-white/60 px-1 py-0.5 dark:bg-gray-900/40">
                <span class="text-[10px] leading-tight font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">
                  Temp
                </span>
                <span class="text-base leading-tight font-semibold tabular-nums text-gray-900 dark:text-gray-100">
                  {{ formatTemperature(plant) }}
                </span>
              </span>
            </span>
          </RouterLink>
        </div>
      </template>
    </EnvironmentCard>
  </div>
</template>

<style scoped></style>
