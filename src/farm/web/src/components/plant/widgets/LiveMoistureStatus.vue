<script setup lang="ts">
import { formatSoilMoisture } from '@/util/plantReadings';

defineOptions({ name: 'LiveMoistureStatus' });

defineProps<{
  latestEnvironmentHumidity: number | null;
  latestSoilMoisture: number | null;
}>();

function formatValue(value: number | null, unit = ''): string {
  if (value == null) return '—';
  return unit ? `${Math.round(value)} ${unit}` : Math.round(value).toString();
}
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-gray-600 dark:text-gray-400">
    <span>Environment {{ formatValue(latestEnvironmentHumidity, '%') }}</span>
    <span>Soil {{ formatSoilMoisture(latestSoilMoisture) }}</span>
  </div>
</template>
