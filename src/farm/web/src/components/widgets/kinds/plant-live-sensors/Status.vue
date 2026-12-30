<script setup lang="ts">
import { computed } from 'vue';
import {
  useDashboardLive,
  type DashboardTopic,
} from '@/composables/useDashboardLive';
import MoistureStatus from '@/components/widgets/kinds/plant-live-sensors/parts/MoistureStatus.vue';
import TemperatureStatus from '@/components/widgets/kinds/plant-live-sensors/parts/TemperatureStatus.vue';

defineOptions({ name: 'PlantLiveSensorsStatus' });

const props = defineProps<{
  plantId: number;
  environmentId: number | null;
}>();

const topics = computed<DashboardTopic[]>(() =>
  props.environmentId != null
    ? ['plant-snapshots', 'snapshots']
    : ['plant-snapshots'],
);
const { plantSnapshots, snapshots } = useDashboardLive(topics);

const plantReading = computed(() => plantSnapshots.value.get(props.plantId));
const snapshot = computed(() =>
  props.environmentId != null
    ? snapshots.value.get(props.environmentId)
    : undefined,
);

const latestEnvironmentTemperature = computed(
  () => snapshot.value?.temperature ?? null,
);
const latestSoilTemperature = computed(
  () => plantReading.value?.soil_temperature ?? null,
);
const latestEnvironmentHumidity = computed(
  () => snapshot.value?.humidity ?? null,
);
const latestSoilMoisture = computed(
  () => plantReading.value?.soil_moisture ?? null,
);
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
