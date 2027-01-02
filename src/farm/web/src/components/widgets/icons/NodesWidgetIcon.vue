<script setup lang="ts">
import { CircleStackIcon, CpuChipIcon, MapIcon, SignalIcon } from '@heroicons/vue/24/outline'
import type { WidgetKind } from '@/components/widgets/types'

defineOptions({ name: 'NodesWidgetIcon' })

defineProps<{
  kind: WidgetKind
}>()
</script>

<template>
  <span
    class="inline-flex size-4 shrink-0 items-center justify-center text-gray-500 dark:text-gray-400"
    aria-hidden="true"
  >
    <CpuChipIcon v-if="kind === 'node'" class="size-4" />
    <MapIcon v-else-if="kind === 'node-map'" class="size-4" />
    <SignalIcon v-else-if="kind === 'can-bus'" class="size-4" />
    <CircleStackIcon v-else class="size-4" />
  </span>
</template>
