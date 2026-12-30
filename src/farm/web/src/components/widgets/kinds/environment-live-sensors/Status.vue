<script setup lang="ts">
import { computed } from 'vue';
import type { EnvironmentLiveSensorsStatusData } from '@/components/widgets/data/types';
import EnvironmentLiveValueStatusPart from '@/components/widgets/kinds/environment-live-sensors/parts/ValueStatus.vue';

defineOptions({ name: 'EnvironmentLiveSensorsStatus' });

const props = defineProps<{
  data: EnvironmentLiveSensorsStatusData;
}>();

const temperature = computed(() => props.data.temperature);
const humidity = computed(() => props.data.humidity);
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1">
    <EnvironmentLiveValueStatusPart label="Temp" :value="temperature" unit="°C" />
    <EnvironmentLiveValueStatusPart label="Humidity" :value="humidity" unit="%" />
  </div>
</template>
