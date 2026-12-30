<script setup lang="ts">
import { computed } from 'vue';
import { usePlantHistoryData } from '@/composables/usePlantHistoryData';
import StageSummaryStatus from '@/components/widgets/kinds/plant-history/parts/StageSummaryStatus.vue';

defineOptions({ name: 'PlantHistoryStatus' });

const props = defineProps<{
  plantId: number;
  cropId: number | null;
}>();

const { records, stageSummaries } = usePlantHistoryData(
  () => props.plantId,
  () => props.cropId,
);

const count = computed(() => records.value.length);
const stageCount = computed(() => stageSummaries.value.length);
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-gray-600 dark:text-gray-400">
    <StageSummaryStatus :stage-count="stageCount" />
    <span>{{ count }} {{ count === 1 ? 'reading' : 'readings' }}</span>
  </div>
</template>
