<script setup lang="ts">
import greenhouseIcon from '@/assets/ai/placeholder-greenhouse.svg?raw';
import CanChipGlyph from '@/components/CanChipGlyph.vue';
import type { WidgetKind } from './registry';

defineOptions({ name: 'WidgetIcon' });

defineProps<{
  kind: WidgetKind;
}>();
</script>

<template>
  <span
    class="inline-flex size-4 shrink-0 items-center justify-center text-gray-500 dark:text-gray-400"
    aria-hidden="true"
  >
    <span
      v-if="kind === 'environment'"
      class="[&_svg]:size-4"
      v-html="greenhouseIcon"
    ></span>
    <svg
      v-else-if="kind === 'node-map'"
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      stroke-width="1.5"
      stroke-linecap="round"
      stroke-linejoin="round"
      class="size-4"
    >
      <circle cx="6" cy="6" r="2.25" />
      <circle cx="18" cy="6" r="2.25" />
      <circle cx="6" cy="18" r="2.25" />
      <path d="M6 8.25v7.5" />
      <path d="M18 8.25v.75a4.5 4.5 0 0 1-4.5 4.5H6" />
    </svg>
    <svg
      v-else
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      class="size-4"
      aria-hidden="true"
    >
      <CanChipGlyph />
    </svg>
  </span>
</template>
