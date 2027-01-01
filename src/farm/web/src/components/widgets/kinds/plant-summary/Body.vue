<script setup lang="ts">
import { computed } from 'vue';
import { ExclamationTriangleIcon } from '@heroicons/vue/24/outline';
import type { EnvironmentPublic, PlantPublic } from '@/api/types.gen';
import type { LiveChartAxisRanges, LiveChartSeries } from '@/components/LiveChart.vue';
import LiveChart from '@/components/LiveChart.vue';
import LightScheduleDays from '@/components/LightScheduleDays.vue';
import PlantGauges from '@/components/plant/PlantGauges.vue';
import CircleGauge from '@/components/ui/CircleGauge.vue';
import {
  useDashboardLive,
  type DashboardTopic,
} from '@/composables/useDashboardLive';
import { usePlantLiveCharts } from '@/composables/usePlantLiveCharts';
import { useScheduleTargets } from '@/composables/useScheduleTargets';

defineOptions({ name: 'PlantSummaryBody' });

interface TargetRange {
  min: number;
  max: number;
}

const props = defineProps<{
  plant: PlantPublic;
  environment: EnvironmentPublic | null;
}>();

const topics = computed<DashboardTopic[]>(() =>
  props.environment
    ? ['plant-snapshots', 'snapshots']
    : ['plant-snapshots'],
);
const { plantSnapshots, snapshots } = useDashboardLive(topics);
const { schedule, activeTargets } = useScheduleTargets(
  () => props.environment?.id ?? null,
);
const {
  temperatureChartData,
  temperatureChartSeries,
  temperatureValueBands,
  moistureChartData,
  moistureChartSeries,
  moistureValueBands,
  xRange,
} = usePlantLiveCharts(
  () => props.plant.id,
  () => props.environment?.id ?? null,
  activeTargets,
);

const compactTemperatureSeries: LiveChartSeries[] = [
  { ...temperatureChartSeries[0]!, label: 'Air' },
  { ...temperatureChartSeries[1]!, label: 'Soil' },
];
const compactMoistureSeries: LiveChartSeries[] = [
  { ...moistureChartSeries[0]!, label: 'RH %' },
  { ...moistureChartSeries[1]!, label: 'Soil' },
];

const moistureAxisRanges = computed<LiveChartAxisRanges>(() => {
  const min = props.plant.soil_moisture_min;
  const max = props.plant.soil_moisture_max;
  if (min == null || max == null || max <= min) return {};
  return { right: [min, max] };
});

const reading = computed(
  () => plantSnapshots.value.get(props.plant.id) ?? null,
);
const environmentTemperature = computed(() => {
  const environment = props.environment;
  if (!environment) return null;
  return snapshots.value.get(environment.id)?.temperature ?? null;
});
const environmentHumidity = computed(() => {
  const environment = props.environment;
  if (!environment) return null;
  return snapshots.value.get(environment.id)?.humidity ?? null;
});

function expectedRange(
  target: number | null | undefined,
  tolerance: number | null | undefined,
): TargetRange | null {
  if (target == null || tolerance == null) return null;
  return { min: target - tolerance, max: target + tolerance };
}

const environmentTemperatureRange = computed(() =>
  expectedRange(
    activeTargets.value?.target_temperature,
    activeTargets.value?.temperature_tolerance,
  ),
);
const environmentHumidityRange = computed(() =>
  expectedRange(
    activeTargets.value?.target_humidity,
    activeTargets.value?.humidity_tolerance,
  ),
);

function percentInRange(
  value: number | null,
  range: TargetRange | null | undefined,
): number | null {
  if (value == null || !range || range.max <= range.min) return null;
  return ((value - range.min) / (range.max - range.min)) * 100;
}

function isInRange(
  value: number | null,
  range: TargetRange | null | undefined,
): boolean {
  if (value == null || !range || range.max <= range.min) return true;
  return value >= range.min && value <= range.max;
}

const environmentTemperatureDisplay = computed(() =>
  environmentTemperature.value == null
    ? '—'
    : `${Math.round(environmentTemperature.value)} °C`,
);
const environmentHumidityDisplay = computed(() =>
  environmentHumidity.value == null
    ? '—'
    : `${Math.round(environmentHumidity.value)} %`,
);
const environmentTemperaturePercent = computed(() =>
  percentInRange(environmentTemperature.value, environmentTemperatureRange.value),
);
const environmentHumidityPercent = computed(() =>
  percentInRange(environmentHumidity.value, environmentHumidityRange.value),
);
const environmentTemperatureInRange = computed(() =>
  isInRange(environmentTemperature.value, environmentTemperatureRange.value),
);
const environmentHumidityInRange = computed(() =>
  isInRange(environmentHumidity.value, environmentHumidityRange.value),
);
const environmentTemperatureAriaLabel = computed(() => {
  const percent =
    environmentTemperaturePercent.value == null
      ? '—'
      : `${Math.round(environmentTemperaturePercent.value)}%`;
  return `Environment temperature ${environmentTemperatureDisplay.value} (${percent} of target range)`;
});
const environmentHumidityAriaLabel = computed(() => {
  const percent =
    environmentHumidityPercent.value == null
      ? '—'
      : `${Math.round(environmentHumidityPercent.value)}%`;
  return `Environment humidity ${environmentHumidityDisplay.value} (${percent} of target range)`;
});
</script>

<template>
  <div class="pt-4">
    <LightScheduleDays
      v-if="environment"
      class="mb-3"
      :schedule="schedule"
      :label="environment.name"
    />
    <div
      v-if="reading?.sensor_fault || reading?.flow_stalled || !reading"
      class="flex flex-wrap items-center gap-3"
    >
      <span
        v-if="reading?.sensor_fault"
        class="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-1 text-xs font-medium text-amber-800 dark:bg-amber-950/40 dark:text-amber-300"
      >
        <ExclamationTriangleIcon class="size-3.5" aria-hidden="true" />
        Sensor fault
      </span>
      <span
        v-if="reading?.flow_stalled"
        class="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-1 text-xs font-medium text-amber-800 dark:bg-amber-950/40 dark:text-amber-300"
      >
        <ExclamationTriangleIcon class="size-3.5" aria-hidden="true" />
        No water flow
      </span>
      <span v-if="!reading" class="text-xs text-gray-500 dark:text-gray-400">
        Waiting for soil readings from this plant node.
      </span>
    </div>

    <div class="mt-4 grid gap-3 md:grid-cols-2">
      <section>
        <div class="flex flex-wrap items-center justify-center gap-3">
          <CircleGauge
            label="Air temp"
            :value="environmentTemperatureDisplay"
            :description="environmentTemperatureAriaLabel"
            :percent="environmentTemperaturePercent"
            :in-range="environmentTemperatureInRange"
          />
          <PlantGauges :plant="plant" :reading="reading" sensor="soil-temperature" />
        </div>
        <h4 class="mt-2 mb-1 text-center text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
          Temperature · 15 min
        </h4>
        <LiveChart
          :data="temperatureChartData"
          :series="compactTemperatureSeries"
          :value-bands="temperatureValueBands"
          :x-range="xRange"
          :max-height="110"
          compact
        />
      </section>
      <section>
        <div class="flex flex-wrap items-center justify-center gap-3">
          <CircleGauge
            label="Humidity"
            :value="environmentHumidityDisplay"
            :description="environmentHumidityAriaLabel"
            :percent="environmentHumidityPercent"
            :in-range="environmentHumidityInRange"
          />
          <PlantGauges :plant="plant" :reading="reading" sensor="moisture" />
        </div>
        <h4 class="mt-2 mb-1 text-center text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
          Moisture · 15 min
        </h4>
        <LiveChart
          :data="moistureChartData"
          :series="compactMoistureSeries"
          :value-bands="moistureValueBands"
          :axis-ranges="moistureAxisRanges"
          :x-range="xRange"
          :max-height="110"
          compact
        />
      </section>
    </div>
  </div>
</template>
