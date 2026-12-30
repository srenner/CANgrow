<script setup lang="ts">
import {
  ClockIcon,
  CpuChipIcon,
  InformationCircleIcon,
  SignalIcon,
} from '@heroicons/vue/24/outline';
import type { PlantWidgetKind } from '@/components/widgets/registries/plant';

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
    <SignalIcon v-else-if="kind === 'live-sensors'" class="size-4" />
    <ClockIcon v-else-if="kind === 'plant-history'" class="size-4" />
    <CpuChipIcon v-else class="size-4" />
  </span>
</template>
