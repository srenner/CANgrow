<script setup lang="ts">
import { computed } from 'vue';
import type { EnvironmentPublic, PlantPublic } from '@/api/types.gen';
import {
  useDashboardLive,
  type DashboardTopic,
} from '@/composables/useDashboardLive';
import StatusChip from '@/components/widgets/StatusChip.vue';
import WidgetStatusBar from '@/components/widgets/WidgetStatusBar.vue';
import { formatSoilMoisture } from '@/util/plantReadings';

defineOptions({ name: 'PlantSummaryStatus' });

const props = defineProps<{
  plant: PlantPublic;
  environment: EnvironmentPublic | null;
}>();

const topics = computed<DashboardTopic[]>(() =>
  props.environment
    ? ['plant-snapshots', 'snapshots']
    : ['plant-snapshots'],
);
const { plantSnapshots, snapshots } = useDashboardLive(topics);

const reading = computed(
  () => plantSnapshots.value.get(props.plant.id) ?? null,
);
const environmentTemperature = computed(() => {
  const environment = props.environment;
  if (!environment) return null;
  return snapshots.value.get(environment.id)?.temperature ?? null;
});
const environmentHumidity = computed(() => {
  const environment = props.environment;
  if (!environment) return null;
  return snapshots.value.get(environment.id)?.humidity ?? null;
});

function formatMeasurement(value: number | null | undefined, digits = 1): string {
  return value == null ? '—' : value.toFixed(digits);
}
</script>

<template>
  <WidgetStatusBar>
    <StatusChip v-if="environment" :to="`/environment/${environment.id}`">
      {{ environment.name }}
    </StatusChip>
    <StatusChip>
      <template #icons>
        <span aria-hidden="true">🌡️</span>
      </template>
      Air {{ formatMeasurement(environmentTemperature, 0) }} °C
    </StatusChip>
    <StatusChip>
      <template #icons>
        <span aria-hidden="true">🌡️</span>
      </template>
      Soil {{ formatMeasurement(reading?.soil_temperature, 0) }} °C
    </StatusChip>
    <StatusChip>
      <template #icons>
        <span aria-hidden="true">💧</span>
      </template>
      Humidity {{ formatMeasurement(environmentHumidity, 0) }} %
    </StatusChip>
    <StatusChip>
      <template #icons>
        <span aria-hidden="true">💧</span>
      </template>
      Moisture {{ formatSoilMoisture(reading?.soil_moisture) }}
    </StatusChip>
    <StatusChip v-if="reading?.sensor_fault" tone="warning">
      Sensor fault
    </StatusChip>
    <StatusChip v-if="reading?.flow_stalled" tone="warning">
      No water flow
    </StatusChip>
  </WidgetStatusBar>
</template>
