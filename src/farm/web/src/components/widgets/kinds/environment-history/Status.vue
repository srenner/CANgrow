<script setup lang="ts">
import { computed } from 'vue';
import { useEnvironmentHistorySummary } from '@/composables/useEnvironmentHistorySummary';
import StatusChip from '@/components/widgets/StatusChip.vue';
import WidgetStatusBar from '@/components/widgets/WidgetStatusBar.vue';

defineOptions({ name: 'EnvironmentHistoryStatus' });

const props = defineProps<{
  environmentId: number;
}>();

const { days } = useEnvironmentHistorySummary(() => props.environmentId);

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

const temperatureRange = computed(() =>
  overallRange((day) => day.temperature_min, (day) => day.temperature_max),
);
const humidityRange = computed(() =>
  overallRange((day) => day.humidity_min, (day) => day.humidity_max),
);

function formatRange(
  range: { min: number | null; max: number | null },
  unit: string,
): string {
  if (range.min == null || range.max == null) return '—';
  return `${range.min.toFixed(1)} – ${range.max.toFixed(1)} ${unit}`;
}
</script>

<template>
  <WidgetStatusBar>
    <StatusChip>Last 7 days</StatusChip>
    <StatusChip>
      <template #icons>
        <span aria-hidden="true">🌡️</span>
      </template>
      Temp {{ formatRange(temperatureRange, '°C') }}
    </StatusChip>
    <StatusChip>
      <template #icons>
        <span aria-hidden="true">💧</span>
      </template>
      Humidity {{ formatRange(humidityRange, '%') }}
    </StatusChip>
  </WidgetStatusBar>
</template>
