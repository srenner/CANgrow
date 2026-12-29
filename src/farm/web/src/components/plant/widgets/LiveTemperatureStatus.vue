<script setup lang="ts">
defineOptions({ name: 'LiveTemperatureStatus' });

defineProps<{
  latestEnvironmentTemperature: number | null;
  latestSoilTemperature: number | null;
}>();

function formatValue(value: number | null, digits = 1): string {
  return value == null ? '—' : `${value.toFixed(digits)} °C`;
}
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-gray-600 dark:text-gray-400">
    <span>Environment {{ formatValue(latestEnvironmentTemperature, 0) }}</span>
    <span>Soil {{ formatValue(latestSoilTemperature, 0) }}</span>
  </div>
</template>
