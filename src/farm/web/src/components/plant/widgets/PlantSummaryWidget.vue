<script setup lang="ts">
import {
  BeakerIcon,
  CloudIcon,
  ExclamationTriangleIcon,
  FireIcon,
  SunIcon,
} from '@heroicons/vue/24/outline';
import AppTooltip from '@/components/ui/AppTooltip.vue';
import { formatSoilMoisture, type PlantLiveReading } from '@/util/plantReadings';

defineOptions({ name: 'PlantSummaryWidget' });

defineProps<{
  reading: PlantLiveReading | null;
  environmentTemperature: number | null;
  environmentHumidity: number | null;
}>();

function formatMeasurement(value: number | null | undefined, digits = 1): string {
  return value == null ? '—' : value.toFixed(digits);
}
</script>

<template>
  <div class="pt-4">
    <div class="flex flex-wrap items-center gap-2">
      <div class="inline-flex items-center gap-2 rounded-full border border-gray-200 bg-gray-50 px-2.5 py-1 text-sm dark:border-gray-700 dark:bg-gray-800/60">
        <BeakerIcon class="size-4 text-sky-600 dark:text-sky-400" aria-hidden="true" />
        <span class="text-[10px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">
          Soil moisture
        </span>
        <AppTooltip :disabled="reading?.soil_moisture == null">
          <template #trigger>
            <span class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
              {{ formatSoilMoisture(reading?.soil_moisture) }}
            </span>
          </template>
          <template #content>{{ reading?.soil_moisture }}</template>
        </AppTooltip>
      </div>

      <div class="inline-flex items-center gap-2 rounded-full border border-gray-200 bg-gray-50 px-2.5 py-1 text-sm dark:border-gray-700 dark:bg-gray-800/60">
        <FireIcon class="size-4 text-red-600 dark:text-red-400" aria-hidden="true" />
        <span class="text-[10px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">
          Soil temp
        </span>
        <AppTooltip :disabled="reading?.soil_temperature == null">
          <template #trigger>
            <span class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
              {{ formatMeasurement(reading?.soil_temperature, 0) }}
            </span>
          </template>
          <template #content>{{ reading?.soil_temperature }} °C</template>
        </AppTooltip>
        <span class="text-xs text-gray-500 dark:text-gray-400">°C</span>
      </div>

      <div class="inline-flex items-center gap-2 rounded-full border border-gray-200 bg-gray-50 px-2.5 py-1 text-sm dark:border-gray-700 dark:bg-gray-800/60">
        <SunIcon class="size-4 text-emerald-600 dark:text-emerald-400" aria-hidden="true" />
        <span class="text-[10px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">
          Environment temp
        </span>
        <AppTooltip :disabled="environmentTemperature == null">
          <template #trigger>
            <span class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
              {{ formatMeasurement(environmentTemperature, 0) }}
            </span>
          </template>
          <template #content>{{ environmentTemperature }} °C</template>
        </AppTooltip>
        <span class="text-xs text-gray-500 dark:text-gray-400">°C</span>
      </div>

      <div class="inline-flex items-center gap-2 rounded-full border border-gray-200 bg-gray-50 px-2.5 py-1 text-sm dark:border-gray-700 dark:bg-gray-800/60">
        <CloudIcon class="size-4 text-cyan-600 dark:text-cyan-400" aria-hidden="true" />
        <span class="text-[10px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">
          Environment humidity
        </span>
        <AppTooltip :disabled="environmentHumidity == null">
          <template #trigger>
            <span class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
              {{ formatMeasurement(environmentHumidity, 0) }}
            </span>
          </template>
          <template #content>{{ environmentHumidity }} %</template>
        </AppTooltip>
        <span class="text-xs text-gray-500 dark:text-gray-400">%</span>
      </div>

      <span
        v-if="reading?.sensor_fault"
        class="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-1 text-xs font-medium text-amber-800 dark:bg-amber-950/40 dark:text-amber-300"
      >
        <ExclamationTriangleIcon class="size-3.5" aria-hidden="true" />
        Sensor fault
      </span>

    </div>

    <p v-if="!reading" class="mt-2 text-xs text-gray-500 dark:text-gray-400">
      Waiting for soil readings from this plant node.
    </p>
  </div>
</template>
