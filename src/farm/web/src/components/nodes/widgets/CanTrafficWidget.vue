<script setup lang="ts">
import { computed, ref } from 'vue'
import { PauseIcon, PlayIcon, TrashIcon } from '@heroicons/vue/24/outline'
import type { NodePublic } from '@/api/types.gen'
import type { CanBusFrame } from '@/composables/useCanBusStream'
import CanFrameTable from '@/components/can/CanFrameTable.vue'

defineOptions({ name: 'CanTrafficWidget' })

const props = defineProps<{
  frames: CanBusFrame[]
  nodes: NodePublic[]
  paused: boolean
  unavailableMessage: string | null
}>()

const emit = defineEmits<{
  'toggle-pause': []
  clear: []
}>()

const selectedNode = ref('all')

const nodeNames = computed(
  () => new Map(props.nodes.map((node) => [node.id, node.name || node.hardware_uid])),
)

const filteredFrames = computed(() => {
  if (selectedNode.value === 'all') return props.frames
  if (selectedNode.value === 'unattributed') {
    return props.frames.filter((frame) => frame.node_record_id == null)
  }
  const nodeId = Number(selectedNode.value)
  return props.frames.filter((frame) => frame.node_record_id === nodeId)
})

const emptyText = computed(() => {
  if (props.frames.length === 0) return 'No CAN frames received yet.'
  return 'No CAN frames match this filter.'
})
</script>

<template>
  <div class="space-y-3 pt-3">
    <p
      v-if="unavailableMessage"
      class="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-300"
    >
      {{ unavailableMessage }}
    </p>
    <template v-else>
      <div class="flex flex-wrap items-end justify-between gap-2">
        <label class="flex min-w-48 flex-col gap-1 text-xs text-gray-500 dark:text-gray-400">
          Node filter
          <select
            v-model="selectedNode"
            class="rounded-md border border-gray-300 bg-white px-2.5 py-1.5 text-sm text-gray-900 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-100"
          >
            <option value="all">All traffic</option>
            <option value="unattributed">Unattributed</option>
            <option v-for="node in nodes" :key="node.id" :value="String(node.id)">
              {{ node.name || node.hardware_uid }} (CAN {{ node.node_id ?? '—' }})
            </option>
          </select>
        </label>
        <div class="flex items-center gap-2">
          <button
            type="button"
            class="inline-flex items-center gap-1.5 rounded-md border border-gray-300 px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50 dark:border-gray-700 dark:text-gray-200 dark:hover:bg-gray-800"
            @click="emit('toggle-pause')"
          >
            <PlayIcon v-if="paused" class="size-4" aria-hidden="true" />
            <PauseIcon v-else class="size-4" aria-hidden="true" />
            {{ paused ? 'Resume' : 'Pause' }}
          </button>
          <button
            type="button"
            class="inline-flex items-center gap-1.5 rounded-md border border-gray-300 px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50 dark:border-gray-700 dark:text-gray-200 dark:hover:bg-gray-800"
            @click="emit('clear')"
          >
            <TrashIcon class="size-4" aria-hidden="true" />
            Clear
          </button>
        </div>
      </div>

      <p class="text-xs text-gray-500 dark:text-gray-400">
        Showing {{ filteredFrames.length }} of {{ frames.length }} buffered frames, newest first.
      </p>
      <CanFrameTable
        :frames="filteredFrames"
        :node-names="nodeNames"
        :max-rows="100"
        show-node
        :empty-text="emptyText"
      />
    </template>
  </div>
</template>
