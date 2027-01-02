<script setup lang="ts">
import { computed } from 'vue';
import { spikeDensity } from '@/util/nodeHealth';

defineOptions({ name: 'WorkTimeGauge' });

const props = defineProps<{
  loops: number;
  spikes: number;
}>();

const BLOCK_COUNT = 6;

const level = computed(() => {
  const density = spikeDensity(props.loops, props.spikes);
  if (density.saturated) return BLOCK_COUNT;
  if (density.percent <= 0) return 0;
  return Math.max(
    1,
    Math.min(BLOCK_COUNT, Math.ceil((density.percent / 100) * BLOCK_COUNT)),
  );
});
</script>

<template>
  <span class="-translate-y-px inline-flex shrink-0 items-center gap-0.5" aria-hidden="true">
    <span
      v-for="index in BLOCK_COUNT"
      :key="index"
      class="h-3 w-1 rounded-[1px] transition-colors duration-300"
      :class="
        index <= level
          ? 'bg-emerald-500 dark:bg-emerald-400'
          : 'bg-gray-300 dark:bg-gray-600'
      "
    ></span>
  </span>
</template>
