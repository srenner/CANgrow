<script setup lang="ts">
defineOptions({ name: 'ReadingsByStageStatus' });

defineProps<{
  stageCount: number;
}>();
</script>

<template>
  <span class="text-sm text-gray-600 dark:text-gray-400">
    {{ stageCount }} {{ stageCount === 1 ? 'stage' : 'stages' }}
  </span>
</template>
