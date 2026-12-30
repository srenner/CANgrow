<script setup lang="ts">
import type { PlantSummaryStatusData } from '@/components/widgets/data/types';
import { formatSoilMoisture } from '@/util/plantReadings';

defineOptions({ name: 'PlantSummaryStatus' });

defineProps<{
  data: PlantSummaryStatusData;
}>();

function formatMeasurement(value: number | null | undefined, digits = 1): string {
  return value == null ? '—' : value.toFixed(digits);
}
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
    <span v-if="data.environment" class="text-gray-600 dark:text-gray-400">
      {{ data.environment.name }}
    </span>
    <span class="text-gray-600 dark:text-gray-400">
      Moisture {{ formatSoilMoisture(data.reading?.soil_moisture) }}
    </span>
    <span class="text-gray-600 dark:text-gray-400">
      Soil {{ formatMeasurement(data.reading?.soil_temperature, 0) }} °C
    </span>
    <span class="text-gray-600 dark:text-gray-400">
      Environment {{ formatMeasurement(data.environmentTemperature, 0) }} °C /
      {{ formatMeasurement(data.environmentHumidity, 0) }} %
    </span>
    <span v-if="data.reading?.sensor_fault" class="text-xs text-amber-700 dark:text-amber-400">
      Sensor fault
    </span>
  </div>
</template>
