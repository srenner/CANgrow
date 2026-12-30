<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import type { EnvironmentPublic, PlantPublic } from '@/api/types.gen';
import EnvironmentCard from '@/components/EnvironmentCard.vue';
import LightScheduleDays from '@/components/LightScheduleDays.vue';
import PlantCard from '@/components/PlantCard.vue';
import { useDashboardLive } from '@/composables/useDashboardLive';
import { useScheduleTargets } from '@/composables/useScheduleTargets';
import { buildEnvironmentContents } from '@/util/environmentContents';
import { nodeConnectivity, type NodeConnectivityValue } from '@/util/nodes';
import type { PlantLiveReading } from '@/util/plantReadings';

defineOptions({ name: 'EnvironmentBody' });

const props = defineProps<{
  environment: EnvironmentPublic;
}>();

const { crops, plants, nodes, plantSnapshots, errors } = useDashboardLive([
  'crops',
  'plants',
  'nodes',
  'plant-snapshots',
]);
const { schedule, scheduleError } = useScheduleTargets(
  () => props.environment.id,
);

const environment = computed(() => props.environment);
const environmentPlants = computed(
  () =>
    buildEnvironmentContents(
      [props.environment],
      crops.value ?? [],
      plants.value ?? [],
    ).get(props.environment.id)?.plants ?? [],
);
const nodeList = computed(() => nodes.value ?? []);
const fullError = computed(
  () =>
    errors.value.crops ??
    errors.value.plants ??
    errors.value.nodes ??
    errors.value['plant-snapshots'] ??
    scheduleError.value ??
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
  return nodeList.value.find((node) => node.id === plant.node_id) ?? null;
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
    <LightScheduleDays
      class="mb-3"
      :schedule="schedule"
      :label="environment.name"
    />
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
