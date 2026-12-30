<script setup lang="ts">
defineOptions({ name: 'EnvironmentLiveValueStatusPart' });

defineProps<{
  label: string;
  value: number | null;
  unit: string;
}>();

function formatValue(value: number | null, unit: string): string {
  return value == null ? '—' : `${value.toFixed(1)} ${unit}`;
}
</script>

<template>
  <span class="text-sm text-gray-600 dark:text-gray-400">
    {{ label }} {{ formatValue(value, unit) }}
  </span>
</template>
