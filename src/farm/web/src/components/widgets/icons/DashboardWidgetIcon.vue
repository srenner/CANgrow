<script setup lang="ts">
import greenhouseIcon from '@/assets/ai/placeholder-greenhouse.svg?raw';
import CanChipGlyph from '@/components/CanChipGlyph.vue';
import type { WidgetKind } from '@/components/widgets/registries/dashboard';

defineOptions({ name: 'DashboardWidgetIcon' });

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
