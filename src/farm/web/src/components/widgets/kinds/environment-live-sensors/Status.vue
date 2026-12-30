<script setup lang="ts">
import { computed } from 'vue';
import { useDashboardLive } from '@/composables/useDashboardLive';
import EnvironmentLiveValueStatusPart from '@/components/widgets/kinds/environment-live-sensors/parts/ValueStatus.vue';

defineOptions({ name: 'EnvironmentLiveSensorsStatus' });

const props = defineProps<{
  environmentId: number;
}>();

const { snapshots } = useDashboardLive(['snapshots']);

const temperature = computed(
  () => snapshots.value.get(props.environmentId)?.temperature ?? null,
);
const humidity = computed(
  () => snapshots.value.get(props.environmentId)?.humidity ?? null,
);
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1">
    <EnvironmentLiveValueStatusPart label="Temp" :value="temperature" unit="°C" />
    <EnvironmentLiveValueStatusPart label="Humidity" :value="humidity" unit="%" />
  </div>
</template>
