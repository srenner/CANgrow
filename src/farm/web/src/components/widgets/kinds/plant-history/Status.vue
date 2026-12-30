<script setup lang="ts">
import type { PlantHistoryStatusData } from '@/components/widgets/data/types';
import StageSummaryStatus from '@/components/widgets/kinds/plant-history/parts/StageSummaryStatus.vue';

defineOptions({ name: 'PlantHistoryStatus' });

defineProps<{
  data: PlantHistoryStatusData;
}>();
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-gray-600 dark:text-gray-400">
    <StageSummaryStatus :stage-count="data.stageCount" />
    <span>{{ data.count }} {{ data.count === 1 ? 'reading' : 'readings' }}</span>
  </div>
</template>
