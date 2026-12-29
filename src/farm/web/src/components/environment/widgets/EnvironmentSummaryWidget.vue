<script setup lang="ts">
import {
  CloudIcon,
  FireIcon,
  LightBulbIcon,
  SunIcon,
} from '@heroicons/vue/24/outline';
import type { EnvironmentHistoryPublic } from '@/api/types.gen';
import RangeBar from '@/components/RangeBar.vue';

defineOptions({ name: 'EnvironmentSummaryWidget' });

defineProps<{
  record: EnvironmentHistoryPublic | null;
  cropLabel: string;
  temperatureRange?: { min: number; max: number } | null;
  humidityRange?: { min: number; max: number } | null;
}>();

const emit = defineEmits<{
  'change-crop': [];
}>();

function statusLabel(value: boolean | null | undefined): string {
  if (value == null) return '—';
  return value ? 'On' : 'Off';
}

function statusDotClass(value: boolean | null | undefined, onClass: string): string {
  return value ? onClass : 'bg-gray-300 dark:bg-gray-600';
}

function formatValue(value: number | null | undefined): string {
  return value == null ? '—' : value.toFixed(1);
}
</script>

<template>
  <div class="pt-4">
    <div class="mb-2 flex items-center gap-2 text-sm text-gray-700 dark:text-gray-300">
      <span>{{ cropLabel }}</span>
      <button
        type="button"
        class="font-medium text-emerald-700 hover:underline dark:text-emerald-400"
        @click="emit('change-crop')"
      >
        Change
      </button>
    </div>
    <div v-if="record" class="flex flex-wrap items-center gap-2">
      <div class="inline-flex items-center gap-2 rounded-full border border-gray-200 bg-gray-50 px-2.5 py-1 text-sm dark:border-gray-700 dark:bg-gray-800/60">
        <LightBulbIcon class="size-4 text-amber-600 dark:text-amber-400" aria-hidden="true" />
        <span class="text-[10px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">
          Light
        </span>
        <span class="inline-flex items-center gap-1.5 font-semibold text-gray-900 dark:text-gray-100">
          <span class="size-2 rounded-full" :class="statusDotClass(record.light_status, 'bg-amber-400')" aria-hidden="true"></span>
          {{ statusLabel(record.light_status) }}
        </span>
      </div>

      <div class="inline-flex items-center gap-2 rounded-full border border-gray-200 bg-gray-50 px-2.5 py-1 text-sm dark:border-gray-700 dark:bg-gray-800/60">
        <FireIcon class="size-4 text-orange-600 dark:text-orange-400" aria-hidden="true" />
        <span class="text-[10px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">
          Heat
        </span>
        <span class="inline-flex items-center gap-1.5 font-semibold text-gray-900 dark:text-gray-100">
          <span class="size-2 rounded-full" :class="statusDotClass(record.heat_status, 'bg-orange-500')" aria-hidden="true"></span>
          {{ statusLabel(record.heat_status) }}
        </span>
      </div>

      <div class="inline-flex items-center gap-2 rounded-full border border-gray-200 bg-gray-50 px-2.5 py-1 text-sm dark:border-gray-700 dark:bg-gray-800/60">
        <SunIcon class="size-4 text-emerald-600 dark:text-emerald-400" aria-hidden="true" />
        <span class="text-[10px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">
          Temp
        </span>
        <span class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
          {{ formatValue(record.temperature) }}
        </span>
        <span class="text-xs text-gray-500 dark:text-gray-400">°C</span>
        <RangeBar
          v-if="temperatureRange"
          :range="temperatureRange"
          :value="record.temperature"
          unit="°C"
        />
      </div>

      <div class="inline-flex items-center gap-2 rounded-full border border-gray-200 bg-gray-50 px-2.5 py-1 text-sm dark:border-gray-700 dark:bg-gray-800/60">
        <CloudIcon class="size-4 text-cyan-600 dark:text-cyan-400" aria-hidden="true" />
        <span class="text-[10px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">
          Humid
        </span>
        <span class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
          {{ formatValue(record.humidity) }}
        </span>
        <span class="text-xs text-gray-500 dark:text-gray-400">%</span>
        <RangeBar
          v-if="humidityRange"
          :range="humidityRange"
          :value="record.humidity"
          unit="%"
        />
      </div>

    </div>

    <p v-else class="text-xs text-gray-500 dark:text-gray-400">
      Waiting for live environment readings.
    </p>
  </div>
</template>
