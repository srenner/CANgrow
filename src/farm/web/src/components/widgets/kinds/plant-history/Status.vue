<script setup lang="ts">
import { computed } from 'vue';
import { usePlantHistorySummary } from '@/composables/usePlantHistoryData';
import { formatSoilMoisture } from '@/util/plantReadings';
import StatusChip from '@/components/widgets/StatusChip.vue';
import WidgetStatusBar from '@/components/widgets/WidgetStatusBar.vue';

defineOptions({ name: 'PlantHistoryStatus' });

const props = defineProps<{
  plantId: number;
  cropId: number | null;
}>();

const { days } = usePlantHistorySummary(() => props.plantId);

function overallRange(
  pickMin: (day: (typeof days.value)[number]) => number | null | undefined,
  pickMax: (day: (typeof days.value)[number]) => number | null | undefined,
): { min: number | null; max: number | null } {
  let min: number | null = null;
  let max: number | null = null;
  for (const day of days.value) {
    const dayMin = pickMin(day);
    const dayMax = pickMax(day);
    if (dayMin != null && (min == null || dayMin < min)) min = dayMin;
    if (dayMax != null && (max == null || dayMax > max)) max = dayMax;
  }
  return { min, max };
}

const moistureRange = computed(() =>
  overallRange(
    (day) => day.soil_moisture_min,
    (day) => day.soil_moisture_max,
  ),
);
const temperatureRange = computed(() =>
  overallRange(
    (day) => day.soil_temperature_min,
    (day) => day.soil_temperature_max,
  ),
);

function formatMoistureRange(range: { min: number | null; max: number | null }): string {
  if (range.min == null || range.max == null) return '—';
  return `${formatSoilMoisture(range.min)} – ${formatSoilMoisture(range.max)}`;
}

function formatTemperatureRange(range: { min: number | null; max: number | null }): string {
  if (range.min == null || range.max == null) return '—';
  return `${range.min.toFixed(1)} – ${range.max.toFixed(1)} °C`;
}
</script>

<template>
  <WidgetStatusBar>
    <StatusChip>Last 7 days</StatusChip>
    <StatusChip>
      <template #icons>
        <span aria-hidden="true">💧</span>
      </template>
      Moisture {{ formatMoistureRange(moistureRange) }}
    </StatusChip>
    <StatusChip>
      <template #icons>
        <span aria-hidden="true">🌡️</span>
      </template>
      Soil {{ formatTemperatureRange(temperatureRange) }}
    </StatusChip>
  </WidgetStatusBar>
</template>
