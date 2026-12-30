<script setup lang="ts">
import { computed } from 'vue';
import type { PlantPublic } from '@/api/types.gen';
import CircleGauge from '@/components/ui/CircleGauge.vue';
import type { PlantLiveReading } from '@/util/plantReadings';

defineOptions({ name: 'PlantGauges' });

const props = withDefaults(defineProps<{
  plant: PlantPublic;
  reading: PlantLiveReading | null;
  sensor?: 'both' | 'soil-temperature' | 'moisture';
}>(), {
  sensor: 'both',
});

const sensorFault = computed(() => props.reading?.sensor_fault === true);
const moisturePercent = computed<number | null>(() => {
  if (!props.reading || sensorFault.value) return null;
  const raw = props.reading.soil_moisture;
  const min = props.plant.soil_moisture_min;
  const max = props.plant.soil_moisture_max;
  if (raw != null && min != null && max != null && max > min) {
    return ((raw - min) / (max - min)) * 100;
  }
  const percent = props.reading.soil_moisture_percent;
  if (percent == null || Number.isNaN(percent)) return null;
  return percent;
});
const moistureRawDisplay = computed(() => {
  if (!props.reading || sensorFault.value || props.reading.soil_moisture == null) {
    return '—';
  }
  return Math.round(props.reading.soil_moisture).toString();
});
const moistureInRange = computed(() => {
  if (!props.reading || sensorFault.value || props.reading.soil_moisture == null) {
    return true;
  }
  const min = props.plant.soil_moisture_min;
  const max = props.plant.soil_moisture_max;
  if (min == null || max == null || max <= min) return true;
  const raw = props.reading.soil_moisture;
  return raw >= min && raw <= max;
});

const soilTemperatureDisplay = computed(() => {
  if (!props.reading || sensorFault.value || props.reading.soil_temperature == null) {
    return '—';
  }
  return `${Math.round(props.reading.soil_temperature)} °C`;
});
const temperaturePercent = computed<number | null>(() => {
  if (!props.reading || sensorFault.value || props.reading.soil_temperature == null) {
    return null;
  }
  const raw = props.reading.soil_temperature;
  const min = props.plant.soil_temperature_min;
  const max = props.plant.soil_temperature_max;
  if (min == null || max == null || max <= min) return null;
  return ((raw - min) / (max - min)) * 100;
});
const temperatureInRange = computed(() => {
  if (!props.reading || sensorFault.value || props.reading.soil_temperature == null) {
    return true;
  }
  const min = props.plant.soil_temperature_min;
  const max = props.plant.soil_temperature_max;
  if (min == null || max == null || max <= min) return true;
  const raw = props.reading.soil_temperature;
  return raw >= min && raw <= max;
});

const moistureAriaLabel = computed(() => {
  const percent =
    moisturePercent.value == null ? '—' : `${Math.round(moisturePercent.value)}%`;
  return `${props.plant.name} soil moisture ${moistureRawDisplay.value} (${percent} of range)`;
});
const temperatureAriaLabel = computed(() => {
  const percent =
    temperaturePercent.value == null ? '—' : `${Math.round(temperaturePercent.value)}%`;
  return `${props.plant.name} soil temperature ${soilTemperatureDisplay.value} (${percent} of observed range)`;
});
</script>

<template>
  <div class="flex flex-nowrap items-center justify-center gap-2 sm:gap-3">
    <CircleGauge
      v-if="sensor !== 'moisture'"
      label="Soil temp"
      :value="soilTemperatureDisplay"
      :description="temperatureAriaLabel"
      :percent="temperaturePercent"
      :in-range="temperatureInRange"
    />
    <CircleGauge
      v-if="sensor !== 'soil-temperature'"
      label="Moisture"
      :value="moistureRawDisplay"
      :description="moistureAriaLabel"
      :percent="moisturePercent"
      :in-range="moistureInRange"
    />
  </div>
</template>

<style scoped></style>
