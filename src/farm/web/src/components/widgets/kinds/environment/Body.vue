<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import type { EnvironmentPublic, PlantPublic } from '@/api/types.gen';
import EnvironmentCard from '@/components/EnvironmentCard.vue';
import LiveChart from '@/components/LiveChart.vue';
import LightScheduleDays from '@/components/LightScheduleDays.vue';
import PlantCard from '@/components/PlantCard.vue';
import CircleGauge from '@/components/ui/CircleGauge.vue';
import { useDashboardLive } from '@/composables/useDashboardLive';
import { useEnvironmentLiveCharts } from '@/composables/useEnvironmentLiveCharts';
import { useScheduleTargets } from '@/composables/useScheduleTargets';
import { buildEnvironmentContents } from '@/util/environmentContents';
import { nodeConnectivity, type NodeConnectivityValue } from '@/util/nodes';
import type { PlantLiveReading } from '@/util/plantReadings';

defineOptions({ name: 'EnvironmentBody' });

const props = defineProps<{
  environment: EnvironmentPublic;
}>();

const { snapshots, crops, plants, nodes, plantSnapshots, errors } = useDashboardLive([
  'snapshots',
  'crops',
  'plants',
  'nodes',
  'plant-snapshots',
]);
const { schedule, activeTargets, scheduleError } = useScheduleTargets(
  () => props.environment.id,
);
const {
  temperatureChartData,
  temperatureChartSeries,
  temperatureValueBands,
  humidityChartData,
  humidityChartSeries,
  humidityValueBands,
  xRange,
} = useEnvironmentLiveCharts(
  () => props.environment.id,
  activeTargets,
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
    errors.value.snapshots ??
    errors.value.crops ??
    errors.value.plants ??
    errors.value.nodes ??
    errors.value['plant-snapshots'] ??
    scheduleError.value ??
    null,
);

const snapshot = computed(() => snapshots.value.get(props.environment.id) ?? null);

interface TargetRange {
  min: number;
  max: number;
}

function expectedRange(
  target: number | null | undefined,
  tolerance: number | null | undefined,
): TargetRange | null {
  if (target == null || tolerance == null) return null;
  return { min: target - tolerance, max: target + tolerance };
}

function percentInRange(
  value: number | null | undefined,
  range: TargetRange | null | undefined,
): number | null {
  if (value == null || !range || range.max <= range.min) return null;
  return ((value - range.min) / (range.max - range.min)) * 100;
}

function isInRange(
  value: number | null | undefined,
  range: TargetRange | null | undefined,
): boolean {
  if (value == null || !range || range.max <= range.min) return true;
  return value >= range.min && value <= range.max;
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
const temperatureDisplay = computed(() =>
  snapshot.value?.temperature == null
    ? '—'
    : `${Math.round(snapshot.value.temperature)} °C`,
);
const humidityDisplay = computed(() =>
  snapshot.value?.humidity == null
    ? '—'
    : `${Math.round(snapshot.value.humidity)} %`,
);
const temperaturePercent = computed(() =>
  percentInRange(snapshot.value?.temperature, temperatureRange.value),
);
const humidityPercent = computed(() =>
  percentInRange(snapshot.value?.humidity, humidityRange.value),
);
const temperatureInRange = computed(() =>
  isInRange(snapshot.value?.temperature, temperatureRange.value),
);
const humidityInRange = computed(() =>
  isInRange(snapshot.value?.humidity, humidityRange.value),
);
const temperatureAriaLabel = computed(() => {
  const percent =
    temperaturePercent.value == null
      ? '—'
      : `${Math.round(temperaturePercent.value)}%`;
  return `Environment temperature ${temperatureDisplay.value} (${percent} of target range)`;
});
const humidityAriaLabel = computed(() => {
  const percent =
    humidityPercent.value == null
      ? '—'
      : `${Math.round(humidityPercent.value)}%`;
  return `Environment humidity ${humidityDisplay.value} (${percent} of target range)`;
});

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
    <div class="mb-3 grid gap-3 md:grid-cols-2">
      <section class="rounded-lg border border-gray-200 bg-gray-50 p-3 dark:border-gray-800 dark:bg-gray-800/40">
        <div class="flex flex-wrap items-center justify-center gap-3">
          <CircleGauge
            label="Air temp"
            :value="temperatureDisplay"
            :description="temperatureAriaLabel"
            :percent="temperaturePercent"
            :in-range="temperatureInRange"
          />
        </div>
        <h4 class="mt-2 mb-1 text-center text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
          Temperature · 15 min
        </h4>
        <LiveChart
          :data="temperatureChartData"
          :series="temperatureChartSeries"
          :value-bands="temperatureValueBands"
          :x-range="xRange"
          :max-height="110"
          compact
        />
      </section>
      <section class="rounded-lg border border-gray-200 bg-gray-50 p-3 dark:border-gray-800 dark:bg-gray-800/40">
        <div class="flex flex-wrap items-center justify-center gap-3">
          <CircleGauge
            label="Humidity"
            :value="humidityDisplay"
            :description="humidityAriaLabel"
            :percent="humidityPercent"
            :in-range="humidityInRange"
          />
        </div>
        <h4 class="mt-2 mb-1 text-center text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
          Humidity · 15 min
        </h4>
        <LiveChart
          :data="humidityChartData"
          :series="humidityChartSeries"
          :value-bands="humidityValueBands"
          :x-range="xRange"
          :max-height="110"
          compact
        />
      </section>
    </div>
    <EnvironmentCard
      embedded
      :env="environment"
    >
      <template #contents>
        <div v-if="environmentPlants.length" class="mt-3">
          <h4 class="mb-1 text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
            Plants
          </h4>
          <div class="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4">
            <PlantCard
              v-for="plant in environmentPlants"
              :key="plant.id"
              :plant="plant"
              :reading="readingFor(plant)"
              :connectivity="plantConnectivity(plant)"
            />
          </div>
        </div>
      </template>
    </EnvironmentCard>
  </div>
</template>

<style scoped></style>
