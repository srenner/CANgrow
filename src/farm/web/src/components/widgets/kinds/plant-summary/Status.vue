<script setup lang="ts">
import { computed } from 'vue';
import type { EnvironmentPublic, PlantPublic } from '@/api/types.gen';
import {
  useDashboardLive,
  type DashboardTopic,
} from '@/composables/useDashboardLive';
import { formatSoilMoisture } from '@/util/plantReadings';

defineOptions({ name: 'PlantSummaryStatus' });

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

function formatMeasurement(value: number | null | undefined, digits = 1): string {
  return value == null ? '—' : value.toFixed(digits);
}
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
    <span v-if="environment" class="text-gray-600 dark:text-gray-400">
      {{ environment.name }}
    </span>
    <span class="text-gray-600 dark:text-gray-400">
      Moisture {{ formatSoilMoisture(reading?.soil_moisture) }}
    </span>
    <span class="text-gray-600 dark:text-gray-400">
      Soil {{ formatMeasurement(reading?.soil_temperature, 0) }} °C
    </span>
    <span class="text-gray-600 dark:text-gray-400">
      Environment {{ formatMeasurement(environmentTemperature, 0) }} °C /
      {{ formatMeasurement(environmentHumidity, 0) }} %
    </span>
    <span v-if="reading?.sensor_fault" class="text-xs text-amber-700 dark:text-amber-400">
      Sensor fault
    </span>
  </div>
</template>
