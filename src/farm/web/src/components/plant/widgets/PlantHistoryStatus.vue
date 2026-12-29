<script setup lang="ts">
defineOptions({ name: 'PlantHistoryStatus' });

defineProps<{
  count: number;
}>();
</script>

<template>
  <span class="text-sm text-gray-600 dark:text-gray-400">
    {{ count }} persisted {{ count === 1 ? 'reading' : 'readings' }}
  </span>
</template>
