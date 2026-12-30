<script setup lang="ts">
import EnvironmentLiveValueStatusPart from '@/components/widgets/kinds/environment-live-sensors/parts/ValueStatus.vue';

defineOptions({ name: 'EnvironmentLiveSensorsStatus' });

defineProps<{
  temperature: number | null;
  humidity: number | null;
}>();
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1">
    <EnvironmentLiveValueStatusPart label="Temp" :value="temperature" unit="°C" />
    <EnvironmentLiveValueStatusPart label="Humidity" :value="humidity" unit="%" />
  </div>
</template>
