<script setup lang="ts">
import {
  CalendarDaysIcon,
  CloudIcon,
  FireIcon,
  HomeModernIcon,
} from '@heroicons/vue/24/outline';
import type { EnvironmentWidgetKind } from './registry';

defineOptions({ name: 'EnvironmentWidgetIcon' });

defineProps<{
  kind: EnvironmentWidgetKind;
}>();
</script>

<template>
  <span
    class="inline-flex size-4 shrink-0 items-center justify-center text-gray-500 dark:text-gray-400"
    aria-hidden="true"
  >
    <HomeModernIcon v-if="kind === 'environment-summary'" class="size-4" />
    <CalendarDaysIcon v-else-if="kind === 'stage-schedule'" class="size-4" />
    <FireIcon v-else-if="kind === 'live-temperature'" class="size-4" />
    <CloudIcon v-else class="size-4" />
  </span>
</template>
