<script setup lang="ts">
import plantIcon from '@/assets/ai/placeholder-plant.svg?raw';
import {
  ClockIcon,
  CpuChipIcon,
  InformationCircleIcon,
} from '@heroicons/vue/24/outline';
import type { WidgetKind } from '@/components/widgets/types';

defineOptions({ name: 'PlantWidgetIcon' });

defineProps<{
  kind: WidgetKind;
}>();
</script>

<template>
  <span
    class="inline-flex size-4 shrink-0 items-center justify-center text-gray-500 dark:text-gray-400"
    aria-hidden="true"
  >
    <InformationCircleIcon v-if="kind === 'plant-summary'" class="size-4" />
    <ClockIcon v-else-if="kind === 'plant-history'" class="size-4" />
    <span
      v-else-if="kind === 'active-crops'"
      class="[&_svg]:size-4"
      v-html="plantIcon"
    ></span>
    <CpuChipIcon v-else class="size-4" />
  </span>
</template>
