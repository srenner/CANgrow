<script setup lang="ts">
import type { PlantLiveSensorsStatusData } from '@/components/widgets/data/types';
import MoistureStatus from '@/components/widgets/kinds/plant-live-sensors/parts/MoistureStatus.vue';
import TemperatureStatus from '@/components/widgets/kinds/plant-live-sensors/parts/TemperatureStatus.vue';

defineOptions({ name: 'PlantLiveSensorsStatus' });

defineProps<{
  data: PlantLiveSensorsStatusData;
}>();
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-gray-600 dark:text-gray-400">
    <TemperatureStatus
      :latest-environment-temperature="data.latestEnvironmentTemperature"
      :latest-soil-temperature="data.latestSoilTemperature"
    />
    <MoistureStatus
      :latest-environment-humidity="data.latestEnvironmentHumidity"
      :latest-soil-moisture="data.latestSoilMoisture"
    />
  </div>
</template>
