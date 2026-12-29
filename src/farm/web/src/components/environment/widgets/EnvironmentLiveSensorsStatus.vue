<script setup lang="ts">
import EnvironmentLiveValueStatus from './EnvironmentLiveValueStatus.vue';

defineOptions({ name: 'EnvironmentLiveSensorsStatus' });

defineProps<{
  temperature: number | null;
  humidity: number | null;
}>();
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1">
    <EnvironmentLiveValueStatus label="Temp" :value="temperature" unit="°C" />
    <EnvironmentLiveValueStatus label="Humidity" :value="humidity" unit="%" />
  </div>
</template>
