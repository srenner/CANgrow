<script setup lang="ts">
import { ClockIcon } from '@heroicons/vue/24/outline';
import { useDateFormatter } from '@/composables/useDateFormatter';
import { formatSoilMoisture, type PlantLiveReading } from '@/util/plantReadings';

defineOptions({ name: 'PlantSummaryStatus' });

defineProps<{
  reading: PlantLiveReading | null;
  environmentTemperature: number | null;
  environmentHumidity: number | null;
}>();

const { formatDate } = useDateFormatter();

function formatMeasurement(value: number | null | undefined, digits = 1): string {
  return value == null ? '—' : value.toFixed(digits);
}
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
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
    <span
      v-if="reading"
      class="inline-flex items-center gap-1 text-xs tabular-nums text-gray-500 dark:text-gray-400 sm:ml-auto"
    >
      <ClockIcon class="size-3.5" aria-hidden="true" />
      as of {{ formatDate(reading.datetime) }}
    </span>
  </div>
</template>
