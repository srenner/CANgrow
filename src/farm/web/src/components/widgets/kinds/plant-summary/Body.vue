<script setup lang="ts">
import { computed } from 'vue';
import { RouterLink } from 'vue-router';
import { ExclamationTriangleIcon } from '@heroicons/vue/24/outline';
import type { PlantSummaryFullData, TargetRange } from '@/components/widgets/data/types';
import PlantGauges from '@/components/plant/PlantGauges.vue';
import CircleGauge from '@/components/ui/CircleGauge.vue';

defineOptions({ name: 'PlantSummaryBody' });

const props = defineProps<{
  data: PlantSummaryFullData;
}>();

function percentInRange(
  value: number | null,
  range: TargetRange | null | undefined,
): number | null {
  if (value == null || !range || range.max <= range.min) return null;
  return ((value - range.min) / (range.max - range.min)) * 100;
}

function isInRange(
  value: number | null,
  range: TargetRange | null | undefined,
): boolean {
  if (value == null || !range || range.max <= range.min) return true;
  return value >= range.min && value <= range.max;
}

const environmentTemperatureDisplay = computed(() =>
  props.data.environmentTemperature == null
    ? '—'
    : `${Math.round(props.data.environmentTemperature)} °C`,
);
const environmentHumidityDisplay = computed(() =>
  props.data.environmentHumidity == null
    ? '—'
    : `${Math.round(props.data.environmentHumidity)} %`,
);
const environmentTemperaturePercent = computed(() =>
  percentInRange(props.data.environmentTemperature, props.data.environmentTemperatureRange),
);
const environmentHumidityPercent = computed(() =>
  percentInRange(props.data.environmentHumidity, props.data.environmentHumidityRange),
);
const environmentTemperatureInRange = computed(() =>
  isInRange(props.data.environmentTemperature, props.data.environmentTemperatureRange),
);
const environmentHumidityInRange = computed(() =>
  isInRange(props.data.environmentHumidity, props.data.environmentHumidityRange),
);
const environmentTemperatureAriaLabel = computed(() => {
  const percent =
    environmentTemperaturePercent.value == null
      ? '—'
      : `${Math.round(environmentTemperaturePercent.value)}%`;
  return `Environment temperature ${environmentTemperatureDisplay.value} (${percent} of target range)`;
});
const environmentHumidityAriaLabel = computed(() => {
  const percent =
    environmentHumidityPercent.value == null
      ? '—'
      : `${Math.round(environmentHumidityPercent.value)}%`;
  return `Environment humidity ${environmentHumidityDisplay.value} (${percent} of target range)`;
});
</script>

<template>
  <div class="pt-4">
    <p v-if="data.environment" class="mb-2 text-sm text-gray-600 dark:text-gray-400">
      Environment:
      <RouterLink
        :to="`/environment/${data.environment.id}`"
        class="font-medium text-emerald-700 hover:underline dark:text-emerald-400"
      >
        {{ data.environment.name }}
      </RouterLink>
    </p>
    <div class="flex flex-wrap items-center gap-3">
      <PlantGauges v-if="data.plant" :plant="data.plant" :reading="data.reading" />

      <CircleGauge
        label="Air temp"
        :value="environmentTemperatureDisplay"
        :description="environmentTemperatureAriaLabel"
        :percent="environmentTemperaturePercent"
        :in-range="environmentTemperatureInRange"
      />

      <CircleGauge
        label="Humidity"
        :value="environmentHumidityDisplay"
        :description="environmentHumidityAriaLabel"
        :percent="environmentHumidityPercent"
        :in-range="environmentHumidityInRange"
      />

      <span
        v-if="data.reading?.sensor_fault"
        class="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-1 text-xs font-medium text-amber-800 dark:bg-amber-950/40 dark:text-amber-300"
      >
        <ExclamationTriangleIcon class="size-3.5" aria-hidden="true" />
        Sensor fault
      </span>

    </div>

    <p v-if="!data.reading" class="mt-2 text-xs text-gray-500 dark:text-gray-400">
      Waiting for soil readings from this plant node.
    </p>
  </div>
</template>
