<script setup lang="ts">
import { computed } from 'vue';

defineOptions({ name: 'CircleGauge' });

const props = withDefaults(
  defineProps<{
    label: string;
    value: string;
    description: string;
    percent?: number | null;
    inRange?: boolean;
  }>(),
  {
    percent: null,
    inRange: true,
  },
);

const GAUGE_RADIUS = 15.5;
const GAUGE_CIRCUMFERENCE = 2 * Math.PI * GAUGE_RADIUS;

const clampedPercent = computed(() => {
  if (props.percent == null) return null;
  return Math.min(100, Math.max(0, props.percent));
});
const gaugeDash = computed(() =>
  clampedPercent.value == null
    ? 0
    : (clampedPercent.value / 100) * GAUGE_CIRCUMFERENCE,
);
const gaugeStrokeClass = computed(() =>
  props.inRange
    ? 'stroke-emerald-500 dark:stroke-emerald-400'
    : 'stroke-orange-500 dark:stroke-orange-400',
);
</script>

<template>
  <div
    class="relative inline-flex size-16 items-center justify-center sm:size-20"
    role="img"
    :aria-label="description"
  >
    <svg class="size-16 -rotate-90 sm:size-20" viewBox="0 0 36 36" aria-hidden="true">
      <circle
        cx="18"
        cy="18"
        :r="GAUGE_RADIUS"
        fill="none"
        stroke-width="3"
        class="stroke-gray-200 dark:stroke-gray-700"
      />
      <circle
        v-if="clampedPercent != null"
        cx="18"
        cy="18"
        :r="GAUGE_RADIUS"
        fill="none"
        stroke-width="3"
        stroke-linecap="round"
        :stroke-dasharray="`${gaugeDash} ${GAUGE_CIRCUMFERENCE}`"
        :class="gaugeStrokeClass"
      />
    </svg>
    <div class="absolute inset-0 flex flex-col items-center justify-center">
      <span class="text-base leading-none font-semibold tabular-nums text-gray-900 dark:text-gray-100 sm:text-lg">
        {{ value }}
      </span>
      <span class="mt-0.5 text-[8px] leading-none font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400 sm:text-[9px]">
        {{ label }}
      </span>
    </div>
  </div>
</template>

<style scoped></style>
