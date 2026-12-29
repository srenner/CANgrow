<script setup lang="ts">
import LiveMoistureStatus from './LiveMoistureStatus.vue';
import LiveTemperatureStatus from './LiveTemperatureStatus.vue';

defineOptions({ name: 'LiveSensorsStatus' });

defineProps<{
  latestEnvironmentTemperature: number | null;
  latestSoilTemperature: number | null;
  latestEnvironmentHumidity: number | null;
  latestSoilMoisture: number | null;
}>();
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-gray-600 dark:text-gray-400">
    <LiveTemperatureStatus
      :latest-environment-temperature="latestEnvironmentTemperature"
      :latest-soil-temperature="latestSoilTemperature"
    />
    <LiveMoistureStatus
      :latest-environment-humidity="latestEnvironmentHumidity"
      :latest-soil-moisture="latestSoilMoisture"
    />
  </div>
</template>
