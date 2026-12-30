<script setup lang="ts">
import MoistureStatus from '@/components/widgets/kinds/plant-live-sensors/parts/MoistureStatus.vue';
import TemperatureStatus from '@/components/widgets/kinds/plant-live-sensors/parts/TemperatureStatus.vue';

defineOptions({ name: 'PlantLiveSensorsStatus' });

defineProps<{
  latestEnvironmentTemperature: number | null;
  latestSoilTemperature: number | null;
  latestEnvironmentHumidity: number | null;
  latestSoilMoisture: number | null;
}>();
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-gray-600 dark:text-gray-400">
    <TemperatureStatus
      :latest-environment-temperature="latestEnvironmentTemperature"
      :latest-soil-temperature="latestSoilTemperature"
    />
    <MoistureStatus
      :latest-environment-humidity="latestEnvironmentHumidity"
      :latest-soil-moisture="latestSoilMoisture"
    />
  </div>
</template>
