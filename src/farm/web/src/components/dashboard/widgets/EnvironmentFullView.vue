<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import type { EnvironmentPublic, PlantPublic } from '@/api/types.gen';
import EnvironmentCard from '@/components/EnvironmentCard.vue';
import LightScheduleBar from '@/components/LightScheduleBar.vue';
import PlantCard from '@/components/PlantCard.vue';
import {
  useDashboardLive,
  type DashboardTopic,
} from '@/composables/useDashboardLive';
import { buildEnvironmentContents } from '@/util/environmentContents';
import { nodeConnectivity, type NodeConnectivityValue } from '@/util/nodes';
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

const todayDay = computed(() => schedule.value?.active?.day ?? null);
const tomorrowDay = computed(() =>
  todayDay.value == null ? null : (todayDay.value + 1) % 7,
);

function lightBandsForDay(day: number | null) {
  const activeSchedule = schedule.value;
  if (!activeSchedule || day == null) return [];
  return (activeSchedule.bands ?? []).filter(
    (band) => band.kind === 'light' && band.day === day,
  );
}

const todayLightBands = computed(() => lightBandsForDay(todayDay.value));
const tomorrowLightBands = computed(() => lightBandsForDay(tomorrowDay.value));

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

function readingFor(plant: PlantPublic): PlantLiveReading | null {
  return plantSnapshots.value.get(plant.id) ?? null;
}
</script>

<template>
  <div class="pt-4">
    <p v-if="fullError" class="mb-2 text-xs text-amber-700 dark:text-amber-400">
      {{ fullError }}
    </p>
    <div v-if="todayDay != null" class="mb-3 w-full space-y-1.5">
      <LightScheduleBar
        :bands="todayLightBands"
        :now-minute="schedule?.active?.minute ?? null"
        :label="`${environment.name} today light schedule`"
        day-label="Today"
        show-axis
        compact
      />
      <LightScheduleBar
        :bands="tomorrowLightBands"
        :label="`${environment.name} tomorrow light schedule`"
        day-label="Tomorrow"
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
          <PlantCard
            v-for="plant in environmentPlants"
            :key="plant.id"
            :plant="plant"
            :reading="readingFor(plant)"
            :connectivity="plantConnectivity(plant)"
          />
        </div>
      </template>
    </EnvironmentCard>
  </div>
</template>

<style scoped></style>
