<script setup lang="ts">
import ReadingsByStageStatus from './ReadingsByStageStatus.vue';

defineOptions({ name: 'PlantHistoryStatus' });

defineProps<{
  count: number;
  stageCount: number;
}>();
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-gray-600 dark:text-gray-400">
    <ReadingsByStageStatus :stage-count="stageCount" />
    <span>{{ count }} {{ count === 1 ? 'reading' : 'readings' }}</span>
  </div>
</template>
