<script setup lang="ts">
import { computed } from 'vue';
import { useEnvironmentHistoryData } from '@/composables/useEnvironmentHistoryData';
import StatusChip from '@/components/widgets/StatusChip.vue';
import WidgetStatusBar from '@/components/widgets/WidgetStatusBar.vue';

defineOptions({ name: 'EnvironmentHistoryStatus' });

const props = defineProps<{
  environmentId: number;
}>();

const { records } = useEnvironmentHistoryData(() => props.environmentId);

const count = computed(() => records.value.length);
</script>

<template>
  <WidgetStatusBar>
    <StatusChip>
      {{ count }} {{ count === 1 ? 'reading' : 'readings' }}
    </StatusChip>
  </WidgetStatusBar>
</template>
