<script setup lang="ts">
import { computed } from 'vue'
import { formatCanId, formatFrameTime } from '@/util/canTelemetry'
import type { CanBusFrame } from '@/composables/useCanBusStream'

defineOptions({ name: 'CanFrameTable' })

const props = withDefaults(
  defineProps<{
    frames: CanBusFrame[]
    nodeNames?: Map<number, string>
    maxRows?: number
    showNode?: boolean
    emptyText?: string
  }>(),
  {
    maxRows: 50,
    showNode: false,
    emptyText: 'No CAN frames yet.',
  },
)

const visibleFrames = computed(() => props.frames.slice(-props.maxRows).reverse())

function nodeLabel(frame: CanBusFrame): string {
  if (frame.node_record_id == null) return 'Unattributed'
  return props.nodeNames?.get(frame.node_record_id) ?? `Node ${frame.node_record_id}`
}
</script>

<template>
  <div
    v-if="visibleFrames.length"
    class="max-h-72 overflow-auto rounded-md border border-gray-200 dark:border-gray-800"
  >
    <table class="min-w-full text-left text-xs">
      <thead class="sticky top-0 bg-gray-50 text-gray-500 dark:bg-gray-800 dark:text-gray-400">
        <tr>
          <th scope="col" class="px-2.5 py-1.5 font-medium">Time</th>
          <th scope="col" class="px-2.5 py-1.5 font-medium">Dir</th>
          <th scope="col" class="px-2.5 py-1.5 font-medium">CAN ID</th>
          <th scope="col" class="px-2.5 py-1.5 font-medium">Label</th>
          <th scope="col" class="px-2.5 py-1.5 font-medium">Data</th>
          <th v-if="showNode" scope="col" class="px-2.5 py-1.5 font-medium">Node</th>
        </tr>
      </thead>
      <tbody class="divide-y divide-gray-100 dark:divide-gray-800">
        <tr v-for="(frame, index) in visibleFrames" :key="`${frame.timestamp}-${index}`">
          <td class="whitespace-nowrap px-2.5 py-1.5 font-mono text-gray-500 dark:text-gray-400">
            {{ formatFrameTime(frame.timestamp) }}
          </td>
          <td class="px-2.5 py-1.5">
            <span
              class="inline-flex rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase"
              :class="
                frame.direction === 'rx'
                  ? 'bg-sky-50 text-sky-700 dark:bg-sky-950/40 dark:text-sky-300'
                  : 'bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300'
              "
            >
              {{ frame.direction }}
            </span>
          </td>
          <td class="whitespace-nowrap px-2.5 py-1.5 font-mono text-gray-700 dark:text-gray-300">
            {{ formatCanId(frame.can_id) }}
          </td>
          <td class="whitespace-nowrap px-2.5 py-1.5 text-gray-700 dark:text-gray-300">
            {{ frame.label }}
          </td>
          <td class="whitespace-nowrap px-2.5 py-1.5 font-mono text-gray-500 dark:text-gray-400">
            {{ frame.data || '—' }}
          </td>
          <td
            v-if="showNode"
            class="whitespace-nowrap px-2.5 py-1.5 text-gray-500 dark:text-gray-400"
          >
            {{ nodeLabel(frame) }}
          </td>
        </tr>
      </tbody>
    </table>
  </div>
  <p
    v-else
    class="rounded-md border border-dashed border-gray-300 px-3 py-4 text-sm text-gray-500 dark:border-gray-700 dark:text-gray-400"
  >
    {{ emptyText }}
  </p>
</template>
