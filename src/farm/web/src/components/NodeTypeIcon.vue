<script setup lang="ts">
import { computed } from 'vue';
import greenhouseIcon from '@/assets/ai/placeholder-greenhouse.svg?raw';
import plantIcon from '@/assets/ai/placeholder-plant.svg?raw';
import type { NodeConnectivityValue } from '@/util/nodes';

const props = withDefaults(
  defineProps<{
    nodeType: string;
    size?: 'sm' | 'md';
    connectivity?: NodeConnectivityValue | null;
  }>(),
  { size: 'md', connectivity: null },
);

const icon = computed(() =>
  props.nodeType === 'environment' ? greenhouseIcon : plantIcon,
);
const tileClass = computed(() => {
  const sizeClass = props.size === 'sm' ? 'size-12' : 'size-16';
  if (props.connectivity === 'online') {
    return `${sizeClass} bg-gradient-to-br from-emerald-50 to-lime-100 text-emerald-700 ring-emerald-200/70 dark:from-emerald-950/60 dark:to-lime-900/30 dark:text-emerald-300 dark:ring-emerald-900/60`;
  }
  if (props.connectivity === 'offline') {
    return `${sizeClass} bg-gradient-to-br from-red-50 to-rose-100 text-red-700 ring-red-200/70 dark:from-red-950/60 dark:to-rose-900/30 dark:text-red-300 dark:ring-red-900/60`;
  }
  if (props.connectivity === 'unknown') {
    return `${sizeClass} bg-gradient-to-br from-gray-50 to-gray-100 text-gray-500 ring-gray-200/70 dark:from-gray-800 dark:to-gray-900/30 dark:text-gray-400 dark:ring-gray-700/60`;
  }
  return `${sizeClass} bg-gradient-to-br from-emerald-50 to-lime-100 text-emerald-700 ring-emerald-200/70 dark:from-emerald-950/60 dark:to-lime-900/30 dark:text-emerald-300 dark:ring-emerald-900/60`;
});
const svgClass = computed(() =>
  props.size === 'sm' ? '[&_svg]:size-8' : '[&_svg]:size-10',
);
</script>

<template>
  <div
    class="inline-flex shrink-0 items-center justify-center rounded-md ring-1 ring-inset"
    :class="tileClass"
    aria-hidden="true"
  >
    <span :class="svgClass" v-html="icon"></span>
  </div>
</template>

<style scoped></style>
