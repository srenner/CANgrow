<script setup lang="ts">
import { computed } from 'vue';
import greenhouseIcon from '@/assets/ai/placeholder-greenhouse.svg?raw';
import plantIcon from '@/assets/ai/placeholder-plant.svg?raw';

const props = withDefaults(
  defineProps<{
    nodeType: string;
    size?: 'sm' | 'md';
  }>(),
  { size: 'md' },
);

const icon = computed(() =>
  props.nodeType === 'environment' ? greenhouseIcon : plantIcon,
);
const tileClass = computed(() =>
  props.size === 'sm' ? 'size-12' : 'size-16',
);
const svgClass = computed(() =>
  props.size === 'sm' ? '[&_svg]:size-8' : '[&_svg]:size-10',
);
</script>

<template>
  <div
    class="inline-flex shrink-0 items-center justify-center rounded-md bg-gradient-to-br from-emerald-50 to-lime-100 text-emerald-700 ring-1 ring-emerald-200/70 ring-inset dark:from-emerald-950/60 dark:to-lime-900/30 dark:text-emerald-300 dark:ring-emerald-900/60"
    :class="tileClass"
    aria-hidden="true"
  >
    <span :class="svgClass" v-html="icon"></span>
  </div>
</template>

<style scoped></style>
