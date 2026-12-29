<script setup lang="ts">
defineOptions({ name: 'LiveTemperatureStatus' });

defineProps<{
  latestEnvironmentTemperature: number | null;
  latestSoilTemperature: number | null;
}>();

function formatValue(value: number | null): string {
  return value == null ? '—' : `${value.toFixed(1)} °C`;
}
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-gray-600 dark:text-gray-400">
    <span>Env {{ formatValue(latestEnvironmentTemperature) }}</span>
    <span>Soil {{ formatValue(latestSoilTemperature) }}</span>
  </div>
</template>
