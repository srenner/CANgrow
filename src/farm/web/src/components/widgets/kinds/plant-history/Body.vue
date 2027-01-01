<script setup lang="ts">
import { computed } from 'vue';
import type { PlantHistoryDay } from '@/api/types.gen';
import { usePlantHistorySummary } from '@/composables/usePlantHistoryData';
import { useDateFormatter } from '@/composables/useDateFormatter';
import { formatSoilMoisture } from '@/util/plantReadings';
import StageSummaryTable from '@/components/widgets/kinds/plant-history/parts/StageSummaryTable.vue';

defineOptions({ name: 'PlantHistoryBody' });

const props = defineProps<{
  plantId: number;
  cropId: number | null;
}>();

const { days, stages } = usePlantHistorySummary(() => props.plantId);

const { formatDay } = useDateFormatter();

const daysWithData = computed(() =>
  days.value.filter((day) => day.sample_minutes > 0),
);
const hasData = computed(() => daysWithData.value.length > 0);
const daysNewestFirst = computed(() => [...days.value].reverse());

const wettestDay = computed<PlantHistoryDay | null>(() => {
  let best: PlantHistoryDay | null = null;
  for (const day of daysWithData.value) {
    if (day.soil_moisture_max == null) continue;
    if (
      best == null ||
      best.soil_moisture_max == null ||
      day.soil_moisture_max > best.soil_moisture_max
    ) {
      best = day;
    }
  }
  return best;
});

const driestDay = computed<PlantHistoryDay | null>(() => {
  let best: PlantHistoryDay | null = null;
  for (const day of daysWithData.value) {
    if (day.soil_moisture_min == null) continue;
    if (
      best == null ||
      best.soil_moisture_min == null ||
      day.soil_moisture_min < best.soil_moisture_min
    ) {
      best = day;
    }
  }
  return best;
});

const warmestDay = computed<PlantHistoryDay | null>(() => {
  let best: PlantHistoryDay | null = null;
  for (const day of daysWithData.value) {
    if (day.soil_temperature_max == null) continue;
    if (
      best == null ||
      best.soil_temperature_max == null ||
      day.soil_temperature_max > best.soil_temperature_max
    ) {
      best = day;
    }
  }
  return best;
});

const coolestDay = computed<PlantHistoryDay | null>(() => {
  let best: PlantHistoryDay | null = null;
  for (const day of daysWithData.value) {
    if (day.soil_temperature_min == null) continue;
    if (
      best == null ||
      best.soil_temperature_min == null ||
      day.soil_temperature_min < best.soil_temperature_min
    ) {
      best = day;
    }
  }
  return best;
});

function formatMeasurement(value: number | null | undefined, digits = 1): string {
  return value == null ? '—' : value.toFixed(digits);
}

function formatMoistureRange(
  min: number | null | undefined,
  avg: number | null | undefined,
  max: number | null | undefined,
): string {
  if (min == null && avg == null && max == null) return '—';
  return [
    formatSoilMoisture(min),
    formatSoilMoisture(avg),
    formatSoilMoisture(max),
  ].join(' · ');
}

function formatTemperatureRange(
  min: number | null | undefined,
  avg: number | null | undefined,
  max: number | null | undefined,
): string {
  if (min == null && avg == null && max == null) return '—';
  return [
    formatMeasurement(min),
    formatMeasurement(avg),
    formatMeasurement(max),
  ].join(' · ');
}
</script>

<template>
  <div class="space-y-6 pt-4">
    <section>
      <h4 class="mb-2 text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
        Last 7 days
      </h4>
      <p v-if="!hasData" class="text-xs text-gray-500 dark:text-gray-400">
        No persisted history for this plant yet.
      </p>
      <template v-else>
        <div class="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <div class="rounded-lg border border-gray-200 p-3 dark:border-gray-800">
            <div class="text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
              Wettest day
            </div>
            <div class="font-mono text-lg font-semibold tabular-nums">
              {{ formatSoilMoisture(wettestDay?.soil_moisture_max) }}
            </div>
            <div class="text-xs text-gray-500 dark:text-gray-400">
              {{ wettestDay ? formatDay(wettestDay.day_start) : '—' }}
            </div>
          </div>
          <div class="rounded-lg border border-gray-200 p-3 dark:border-gray-800">
            <div class="text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
              Driest day
            </div>
            <div class="font-mono text-lg font-semibold tabular-nums">
              {{ formatSoilMoisture(driestDay?.soil_moisture_min) }}
            </div>
            <div class="text-xs text-gray-500 dark:text-gray-400">
              {{ driestDay ? formatDay(driestDay.day_start) : '—' }}
            </div>
          </div>
          <div class="rounded-lg border border-gray-200 p-3 dark:border-gray-800">
            <div class="text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
              Warmest soil
            </div>
            <div class="font-mono text-lg font-semibold tabular-nums">
              {{ formatMeasurement(warmestDay?.soil_temperature_max) }} °C
            </div>
            <div class="text-xs text-gray-500 dark:text-gray-400">
              {{ warmestDay ? formatDay(warmestDay.day_start) : '—' }}
            </div>
          </div>
          <div class="rounded-lg border border-gray-200 p-3 dark:border-gray-800">
            <div class="text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
              Coolest soil
            </div>
            <div class="font-mono text-lg font-semibold tabular-nums">
              {{ formatMeasurement(coolestDay?.soil_temperature_min) }} °C
            </div>
            <div class="text-xs text-gray-500 dark:text-gray-400">
              {{ coolestDay ? formatDay(coolestDay.day_start) : '—' }}
            </div>
          </div>
        </div>
        <div class="mt-3 overflow-auto">
          <table class="table table-sm">
            <thead>
              <tr>
                <th scope="col">Day</th>
                <th scope="col" class="text-right">Moisture (min · avg · max)</th>
                <th scope="col" class="text-right">Soil temp °C (min · avg · max)</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="day in daysNewestFirst"
                :key="day.day_start"
                :class="day.sample_minutes === 0 ? 'opacity-50' : ''"
              >
                <td class="whitespace-nowrap">{{ formatDay(day.day_start) }}</td>
                <td class="text-right whitespace-nowrap tabular-nums">
                  {{ formatMoistureRange(day.soil_moisture_min, day.soil_moisture_avg, day.soil_moisture_max) }}
                </td>
                <td class="text-right whitespace-nowrap tabular-nums">
                  {{ formatTemperatureRange(day.soil_temperature_min, day.soil_temperature_avg, day.soil_temperature_max) }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </template>
    </section>
    <section>
      <h4 class="mb-2 text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
        Readings by stage
      </h4>
      <StageSummaryTable :stages="stages" />
    </section>
  </div>
</template>
