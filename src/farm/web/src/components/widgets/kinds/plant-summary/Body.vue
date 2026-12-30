<script setup lang="ts">
import { computed } from 'vue';
import { RouterLink } from 'vue-router';
import { ExclamationTriangleIcon } from '@heroicons/vue/24/outline';
import type { EnvironmentPublic, PlantPublic } from '@/api/types.gen';
import PlantGauges from '@/components/plant/PlantGauges.vue';
import CircleGauge from '@/components/ui/CircleGauge.vue';
import {
  useDashboardLive,
  type DashboardTopic,
} from '@/composables/useDashboardLive';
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
const { activeTargets } = useScheduleTargets(
  () => props.environment?.id ?? null,
);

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
    <p v-if="environment" class="mb-2 text-sm text-gray-600 dark:text-gray-400">
      Environment:
      <RouterLink
        :to="`/environment/${environment.id}`"
        class="font-medium text-emerald-700 hover:underline dark:text-emerald-400"
      >
        {{ environment.name }}
      </RouterLink>
    </p>
    <div class="flex flex-wrap items-center gap-3">
      <PlantGauges :plant="plant" :reading="reading" />

      <CircleGauge
        label="Air temp"
        :value="environmentTemperatureDisplay"
        :description="environmentTemperatureAriaLabel"
        :percent="environmentTemperaturePercent"
        :in-range="environmentTemperatureInRange"
      />

      <CircleGauge
        label="Humidity"
        :value="environmentHumidityDisplay"
        :description="environmentHumidityAriaLabel"
        :percent="environmentHumidityPercent"
        :in-range="environmentHumidityInRange"
      />

      <span
        v-if="reading?.sensor_fault"
        class="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-1 text-xs font-medium text-amber-800 dark:bg-amber-950/40 dark:text-amber-300"
      >
        <ExclamationTriangleIcon class="size-3.5" aria-hidden="true" />
        Sensor fault
      </span>

    </div>

    <p v-if="!reading" class="mt-2 text-xs text-gray-500 dark:text-gray-400">
      Waiting for soil readings from this plant node.
    </p>
  </div>
</template>
