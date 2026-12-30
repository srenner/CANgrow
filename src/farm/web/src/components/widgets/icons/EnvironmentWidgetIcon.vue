<script setup lang="ts">
import {
  ClockIcon,
  CpuChipIcon,
  HomeModernIcon,
  SignalIcon,
} from '@heroicons/vue/24/outline';
import type { WidgetKind } from '@/components/widgets/types';

defineOptions({ name: 'EnvironmentWidgetIcon' });

defineProps<{
  kind: WidgetKind;
}>();
</script>

<template>
  <span
    class="inline-flex size-4 shrink-0 items-center justify-center text-gray-500 dark:text-gray-400"
    aria-hidden="true"
  >
    <HomeModernIcon v-if="kind === 'environment'" class="size-4" />
    <SignalIcon v-else-if="kind === 'environment-live-sensors'" class="size-4" />
    <ClockIcon v-else-if="kind === 'environment-history'" class="size-4" />
    <CpuChipIcon v-else class="size-4" />
  </span>
</template>
