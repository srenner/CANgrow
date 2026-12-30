<script setup lang="ts">
import { computed } from 'vue';
import { usePlantHistoryData } from '@/composables/usePlantHistoryData';
import StatusChip from '@/components/widgets/StatusChip.vue';
import WidgetStatusBar from '@/components/widgets/WidgetStatusBar.vue';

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
  <WidgetStatusBar>
    <StatusChip>
      {{ stageCount }} {{ stageCount === 1 ? 'stage' : 'stages' }}
    </StatusChip>
    <StatusChip>
      {{ count }} {{ count === 1 ? 'reading' : 'readings' }}
    </StatusChip>
  </WidgetStatusBar>
</template>
