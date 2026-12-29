<script setup lang="ts">
import {
  CircleStackIcon,
  CommandLineIcon,
  CpuChipIcon,
  SignalIcon,
} from '@heroicons/vue/24/outline'
import type { NodesWidgetKind } from './registry'

defineOptions({ name: 'NodesWidgetIcon' })

defineProps<{
  kind: NodesWidgetKind
}>()
</script>

<template>
  <span
    class="inline-flex size-4 shrink-0 items-center justify-center text-gray-500 dark:text-gray-400"
    aria-hidden="true"
  >
    <CpuChipIcon v-if="kind === 'node'" class="size-4" />
    <SignalIcon v-else-if="kind === 'can-bus'" class="size-4" />
    <CommandLineIcon v-else-if="kind === 'can-traffic'" class="size-4" />
    <CircleStackIcon v-else class="size-4" />
  </span>
</template>
