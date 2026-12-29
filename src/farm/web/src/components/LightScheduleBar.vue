<script setup lang="ts">
import { computed } from 'vue';

interface ScheduleBand {
  id?: number;
  start_minute: number;
  end_minute: number;
}

const props = withDefaults(defineProps<{
  bands: ScheduleBand[];
  label: string;
  nowMinute?: number | null;
  dayLabel?: string;
  showAxis?: boolean;
  compact?: boolean;
}>(), {
  nowMinute: null,
  showAxis: false,
  compact: false,
});

const MINUTES_PER_DAY = 24 * 60;
const AXIS_HOURS = [0, 6, 12, 18, 24];

const hasDayLabel = computed(() => props.dayLabel !== undefined);

function bandStyle(band: ScheduleBand): Record<string, string> {
  return {
    left: `${(band.start_minute / MINUTES_PER_DAY) * 100}%`,
    width: `${((band.end_minute - band.start_minute) / MINUTES_PER_DAY) * 100}%`,
  };
}

function nowStyle(minute: number): Record<string, string> {
  return { left: `${(minute / MINUTES_PER_DAY) * 100}%` };
}

function minutesToTime(minutes: number): string {
  const hours = Math.floor(minutes / 60);
  const mins = minutes % 60;
  return `${String(hours).padStart(2, '0')}:${String(mins).padStart(2, '0')}`;
}
</script>

<template>
  <div class="space-y-1">
    <div
      v-if="showAxis"
      class="flex items-center gap-2 text-[10px] tabular-nums text-gray-500 dark:text-gray-400"
    >
      <span v-if="hasDayLabel" class="w-16 shrink-0"></span>
      <div class="relative h-3 min-w-0 flex-1">
        <span
          v-for="hour in AXIS_HOURS"
          :key="hour"
          class="absolute whitespace-nowrap"
          :style="{
            left: `${(hour / 24) * 100}%`,
            transform:
              hour === 0
                ? 'translateX(0)'
                : hour === 24
                  ? 'translateX(-100%)'
                  : 'translateX(-50%)',
          }"
        >
          {{ String(hour).padStart(2, '0') }}:00
        </span>
      </div>
    </div>

    <div class="flex items-center gap-2">
      <span
        v-if="hasDayLabel"
        class="w-16 shrink-0 text-xs font-medium text-gray-900 dark:text-gray-100"
      >
        {{ dayLabel }}
      </span>
      <div
        class="relative min-w-0 flex-1 overflow-hidden rounded bg-gray-100 dark:bg-gray-800"
        :class="compact ? 'h-3' : 'h-4'"
        role="img"
        :aria-label="label"
      >
        <span
          v-for="(band, index) in bands"
          :key="band.id ?? index"
          class="absolute inset-y-0 rounded-sm border-l border-r border-amber-500 bg-amber-400/80"
          :style="bandStyle(band)"
          :title="`${minutesToTime(band.start_minute)}–${minutesToTime(band.end_minute)}`"
        ></span>
        <span
          v-if="nowMinute != null"
          class="pointer-events-none absolute -top-1 -bottom-1 z-10 w-1.5 -translate-x-1/2 rounded-full border border-black bg-red-600 dark:bg-red-500"
          :style="nowStyle(nowMinute)"
          :title="`Now ${minutesToTime(nowMinute)}`"
        ></span>
      </div>
    </div>
  </div>
</template>

<style scoped></style>
