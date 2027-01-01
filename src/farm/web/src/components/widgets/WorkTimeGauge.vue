<script setup lang="ts">
import { computed } from 'vue';

defineOptions({ name: 'WorkTimeGauge' });

const props = withDefaults(
  defineProps<{
    minMs: number;
    avgMs: number;
    maxMs: number;
    history?: number[];
  }>(),
  {
    history: () => [],
  },
);

const markerPercent = computed(() => {
  const span = props.maxMs - props.minMs;
  if (span <= 0) return 50;
  const ratio = (props.avgMs - props.minMs) / span;
  return Math.max(0, Math.min(100, Math.round(ratio * 100)));
});

const sparklinePoints = computed(() => {
  const values = props.history;
  if (values.length < 2) return '';
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const width = 24;
  const height = 10;
  const stepX = width / (values.length - 1);
  return values
    .map((value, index) => {
      const x = index * stepX;
      const y = height - ((value - min) / span) * (height - 2) - 1;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ');
});
</script>

<template>
  <span class="inline-flex items-center gap-1.5 whitespace-nowrap">
    <span>{{ minMs }}–{{ maxMs }} ms</span>
    <span
      class="relative inline-block h-1.5 w-14 rounded-full bg-current/20"
      aria-hidden="true"
    >
      <span
        class="absolute top-1/2 h-3 w-0.5 -translate-x-1/2 -translate-y-1/2 bg-current"
        :style="{ left: `${markerPercent}%` }"
      ></span>
    </span>
    <span>avg {{ avgMs }} ms</span>
    <svg
      v-if="sparklinePoints"
      class="h-2.5 w-6 shrink-0"
      viewBox="0 0 24 10"
      aria-hidden="true"
    >
      <polyline
        :points="sparklinePoints"
        fill="none"
        stroke="currentColor"
        stroke-width="1.5"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
    </svg>
  </span>
</template>
