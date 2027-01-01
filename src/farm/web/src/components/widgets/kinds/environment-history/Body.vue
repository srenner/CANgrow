<script setup lang="ts">
import { computed } from 'vue';
import type { EnvironmentHistoryDay } from '@/api/types.gen';
import { useDateFormatter } from '@/composables/useDateFormatter';
import { useEnvironmentHistorySummary } from '@/composables/useEnvironmentHistorySummary';

defineOptions({ name: 'EnvironmentHistoryBody' });

const props = defineProps<{
  environmentId: number;
}>();

const { days } = useEnvironmentHistorySummary(() => props.environmentId);

const { formatDay } = useDateFormatter();

const daysWithData = computed(() =>
  days.value.filter((day) => day.sample_minutes > 0),
);
const hasData = computed(() => daysWithData.value.length > 0);
const daysNewestFirst = computed(() => [...days.value].reverse());

const warmestDay = computed<EnvironmentHistoryDay | null>(() => {
  let best: EnvironmentHistoryDay | null = null;
  for (const day of daysWithData.value) {
    if (day.temperature_max == null) continue;
    if (
      best == null ||
      best.temperature_max == null ||
      day.temperature_max > best.temperature_max
    ) {
      best = day;
    }
  }
  return best;
});

const coolestDay = computed<EnvironmentHistoryDay | null>(() => {
  let best: EnvironmentHistoryDay | null = null;
  for (const day of daysWithData.value) {
    if (day.temperature_min == null) continue;
    if (
      best == null ||
      best.temperature_min == null ||
      day.temperature_min < best.temperature_min
    ) {
      best = day;
    }
  }
  return best;
});

const peakGas = computed<{ value: number; dayStart: number } | null>(() => {
  let peak: { value: number; dayStart: number } | null = null;
  for (const day of daysWithData.value) {
    if (day.gas_max == null) continue;
    if (peak == null || day.gas_max > peak.value) {
      peak = { value: day.gas_max, dayStart: day.day_start };
    }
  }
  return peak;
});

const totalLightMinutes = computed(() =>
  days.value.reduce((sum, day) => sum + day.light_on_minutes, 0),
);
const totalHeatMinutes = computed(() =>
  days.value.reduce((sum, day) => sum + day.heat_on_minutes, 0),
);

function formatMeasurement(value: number | null | undefined, digits = 1): string {
  return value == null ? '—' : value.toFixed(digits);
}

function formatRange(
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

function formatDuration(minutes: number): string {
  const total = Math.max(0, Math.round(minutes));
  const hours = Math.floor(total / 60);
  const remaining = total % 60;
  return hours > 0 ? `${hours}h ${remaining}m` : `${remaining}m`;
}
</script>

<template>
  <div class="space-y-6 pt-4">
    <section>
      <h4 class="mb-2 text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
        Last 7 days
      </h4>
      <p v-if="!hasData" class="text-xs text-gray-500 dark:text-gray-400">
        No persisted history for this environment yet.
      </p>
      <template v-else>
        <div class="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <div class="rounded-lg border border-gray-200 p-3 dark:border-gray-800">
            <div class="text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
              Warmest day
            </div>
            <div class="font-mono text-lg font-semibold tabular-nums">
              {{ formatMeasurement(warmestDay?.temperature_max) }} °C
            </div>
            <div class="text-xs text-gray-500 dark:text-gray-400">
              {{ warmestDay ? formatDay(warmestDay.day_start) : '—' }}
            </div>
          </div>
          <div class="rounded-lg border border-gray-200 p-3 dark:border-gray-800">
            <div class="text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
              Coolest day
            </div>
            <div class="font-mono text-lg font-semibold tabular-nums">
              {{ formatMeasurement(coolestDay?.temperature_min) }} °C
            </div>
            <div class="text-xs text-gray-500 dark:text-gray-400">
              {{ coolestDay ? formatDay(coolestDay.day_start) : '—' }}
            </div>
          </div>
          <div class="rounded-lg border border-gray-200 p-3 dark:border-gray-800">
            <div class="text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
              Peak gas
            </div>
            <div class="font-mono text-lg font-semibold tabular-nums">
              {{ formatMeasurement(peakGas?.value) }}
            </div>
            <div class="text-xs text-gray-500 dark:text-gray-400">
              {{ peakGas ? formatDay(peakGas.dayStart) : '—' }}
            </div>
          </div>
          <div class="rounded-lg border border-gray-200 p-3 dark:border-gray-800">
            <div class="text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
              Relay on time
            </div>
            <div class="font-mono text-lg font-semibold tabular-nums">
              {{ formatDuration(totalLightMinutes) }} light
            </div>
            <div class="text-xs text-gray-500 dark:text-gray-400">
              {{ formatDuration(totalHeatMinutes) }} heat
            </div>
          </div>
        </div>
        <div class="mt-3 overflow-auto">
          <table class="table table-sm">
            <thead>
              <tr>
                <th scope="col">Day</th>
                <th scope="col" class="text-right">Temp °C (min · avg · max)</th>
                <th scope="col" class="text-right">Humidity % (min · avg · max)</th>
                <th scope="col" class="text-right">Gas max</th>
                <th scope="col" class="text-right">Light</th>
                <th scope="col" class="text-right">Heat</th>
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
                  {{ formatRange(day.temperature_min, day.temperature_avg, day.temperature_max) }}
                </td>
                <td class="text-right whitespace-nowrap tabular-nums">
                  {{ formatRange(day.humidity_min, day.humidity_avg, day.humidity_max) }}
                </td>
                <td class="text-right tabular-nums">
                  {{ formatMeasurement(day.gas_max) }}
                </td>
                <td class="text-right whitespace-nowrap tabular-nums">
                  {{ formatDuration(day.light_on_minutes) }}
                </td>
                <td class="text-right whitespace-nowrap tabular-nums">
                  {{ formatDuration(day.heat_on_minutes) }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </template>
    </section>
  </div>
</template>
