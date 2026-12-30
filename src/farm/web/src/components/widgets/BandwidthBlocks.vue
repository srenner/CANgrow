<script setup lang="ts">
import { computed } from 'vue';

defineOptions({ name: 'BandwidthBlocks' });

const props = defineProps<{
  fps: number | null | undefined;
}>();

const SIGNAL_THRESHOLDS = [1, 2, 4, 8, 16, 32];
const SIGNAL_BLOCKS = SIGNAL_THRESHOLDS.length;

const signalLevel = computed(() => {
  const fps = props.fps ?? 0;
  return SIGNAL_THRESHOLDS.filter((threshold) => fps >= threshold).length;
});
</script>

<template>
  <span class="-translate-y-px inline-flex shrink-0 items-center gap-0.5" aria-hidden="true">
    <span
      v-for="index in SIGNAL_BLOCKS"
      :key="index"
      class="h-3 w-1 rounded-[1px] transition-colors duration-300"
      :class="
        index <= signalLevel
          ? 'bg-emerald-500 dark:bg-emerald-400'
          : 'bg-gray-300 dark:bg-gray-600'
      "
    ></span>
  </span>
</template>
