<script setup lang="ts">
import {
  BeakerIcon,
  ChartBarIcon,
  ClockIcon,
  FireIcon,
  InformationCircleIcon,
} from '@heroicons/vue/24/outline';
import type { PlantWidgetKind } from './registry';

defineOptions({ name: 'PlantWidgetIcon' });

defineProps<{
  kind: PlantWidgetKind;
}>();
</script>

<template>
  <span
    class="inline-flex size-4 shrink-0 items-center justify-center text-gray-500 dark:text-gray-400"
    aria-hidden="true"
  >
    <InformationCircleIcon v-if="kind === 'plant-summary'" class="size-4" />
    <FireIcon v-else-if="kind === 'live-temperature'" class="size-4" />
    <BeakerIcon v-else-if="kind === 'live-moisture'" class="size-4" />
    <ChartBarIcon v-else-if="kind === 'readings-by-stage'" class="size-4" />
    <ClockIcon v-else class="size-4" />
  </span>
</template>
