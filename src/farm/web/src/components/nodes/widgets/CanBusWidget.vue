<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import {
  ChevronDownIcon,
  ChevronUpIcon,
  PauseIcon,
  PlayIcon,
  TrashIcon,
} from '@heroicons/vue/24/outline'
import type { CanBusSummary, NodePublic, SystemStatusPublic } from '@/api/types.gen'
import CanFrameTerminal from '@/components/can/CanFrameTerminal.vue'
import type { CanBusFrame } from '@/composables/useCanBusStream'
import {
  estimateCanBusUtilizationPercent,
  formatAge,
  formatCanId,
} from '@/util/canTelemetry'

defineOptions({ name: 'CanBusWidget' })

const props = defineProps<{
  summary: CanBusSummary | null
  systemStatus: SystemStatusPublic | null
  frames: CanBusFrame[]
  nodes: NodePublic[]
  paused: boolean
  unavailableMessage: string | null
  summaryError: string | null
}>()

const emit = defineEmits<{
  'toggle-pause': []
  clear: []
}>()

const selectedNode = ref('all')
const framesExpanded = ref(false)
const nowMs = ref(Date.now())

let ticker: number | null = null

onMounted(() => {
  ticker = window.setInterval(() => {
    if (!props.paused) nowMs.value = Date.now()
  }, 1000)
})

onBeforeUnmount(() => {
  if (ticker !== null) window.clearInterval(ticker)
})

const busUtilization = computed(() => {
  if (!props.summary) return null
  return estimateCanBusUtilizationPercent(
    props.frames,
    props.summary.frames_per_second,
    nowMs.value,
  )
})

const busUtilizationBarClass = computed(() => {
  const value = busUtilization.value ?? 0
  if (value >= 80) return 'bg-red-500'
  if (value >= 50) return 'bg-amber-500'
  return 'bg-emerald-500'
})

const heartbeatAge = computed(() => {
  const lastSeen = props.systemStatus?.last_seen_at
  if (lastSeen == null) return null
  return Math.max(0, Date.now() - lastSeen)
})

const filteredFrames = computed(() => {
  if (selectedNode.value === 'all') return props.frames
  if (selectedNode.value === 'unattributed') {
    return props.frames.filter((frame) => frame.node_record_id == null)
  }
  const nodeId = Number(selectedNode.value)
  return props.frames.filter((frame) => frame.node_record_id === nodeId)
})

const visibleFrames = computed(() =>
  framesExpanded.value ? filteredFrames.value : filteredFrames.value.slice(-1),
)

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
    <p v-if="summaryError" class="text-xs text-amber-700 dark:text-amber-400">
      {{ summaryError }}
    </p>

    <dl class="grid grid-cols-2 gap-2 text-sm sm:grid-cols-4">
      <div class="rounded-md bg-gray-50 px-3 py-2 dark:bg-gray-800/60">
        <dt class="text-xs text-gray-500 dark:text-gray-400">Farm service</dt>
        <dd class="font-medium text-gray-900 dark:text-gray-100">
          <template v-if="systemStatus">
            {{ systemStatus.online ? 'Online' : 'Offline' }}
          </template>
          <template v-else>Checking…</template>
        </dd>
      </div>
      <div class="rounded-md bg-gray-50 px-3 py-2 dark:bg-gray-800/60">
        <dt class="text-xs text-gray-500 dark:text-gray-400">CAN channel</dt>
        <dd class="font-medium text-gray-900 dark:text-gray-100">
          <template v-if="systemStatus">
            {{ systemStatus.can_connected ? 'Connected' : 'Unavailable' }}
          </template>
          <template v-else>—</template>
        </dd>
      </div>
      <div class="rounded-md bg-gray-50 px-3 py-2 dark:bg-gray-800/60">
        <dt class="text-xs text-gray-500 dark:text-gray-400">Transport</dt>
        <dd class="font-medium text-gray-900 dark:text-gray-100">
          {{ systemStatus?.mode ? systemStatus.mode.toUpperCase() : '—' }}
        </dd>
      </div>
      <div class="rounded-md bg-gray-50 px-3 py-2 dark:bg-gray-800/60">
        <dt class="text-xs text-gray-500 dark:text-gray-400">Heartbeat</dt>
        <dd class="font-medium text-gray-900 dark:text-gray-100">
          {{ formatAge(heartbeatAge) }}
        </dd>
      </div>
      <div class="rounded-md bg-gray-50 px-3 py-2 dark:bg-gray-800/60">
        <dt class="text-xs text-gray-500 dark:text-gray-400">Frame rate</dt>
        <dd class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
          {{ summary ? `${summary.frames_per_second.toFixed(1)} /s` : '—' }}
        </dd>
      </div>
      <div class="rounded-md bg-gray-50 px-3 py-2 dark:bg-gray-800/60">
        <dt class="text-xs text-gray-500 dark:text-gray-400">Buffered</dt>
        <dd class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
          {{ summary ? summary.buffered_frames : '—' }}
        </dd>
      </div>
      <div class="rounded-md bg-gray-50 px-3 py-2 dark:bg-gray-800/60">
        <dt class="text-xs text-gray-500 dark:text-gray-400">Last frame</dt>
        <dd class="font-semibold text-gray-900 dark:text-gray-100">
          {{ formatAge(summary?.last_frame_age_ms) }}
        </dd>
      </div>
      <div class="rounded-md bg-gray-50 px-3 py-2 dark:bg-gray-800/60">
        <dt class="text-xs text-gray-500 dark:text-gray-400">Latest message</dt>
        <dd class="truncate font-medium text-gray-900 dark:text-gray-100">
          <template v-if="summary?.last_frame">
            {{ summary.last_frame.label }}
            <span class="font-mono text-xs text-gray-500 dark:text-gray-400">
              {{ formatCanId(summary.last_frame.can_id) }}
            </span>
          </template>
          <template v-else>—</template>
        </dd>
      </div>
    </dl>

    <div class="rounded-md bg-gray-50 px-3 py-2 dark:bg-gray-800/60">
      <div class="flex items-center justify-between text-xs text-gray-500 dark:text-gray-400">
        <span>Bus utilization (est.)</span>
        <span class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
          {{ busUtilization != null ? `${busUtilization.toFixed(1)}%` : '—' }}
        </span>
      </div>
      <div
        class="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-gray-200 dark:bg-gray-700"
        role="progressbar"
        aria-label="Estimated CAN bus utilization"
        aria-valuemin="0"
        aria-valuemax="100"
        :aria-valuenow="busUtilization != null ? Math.round(busUtilization) : 0"
      >
        <div
          class="h-full rounded-full transition-[width] duration-500"
          :class="busUtilizationBarClass"
          :style="{ width: `${busUtilization ?? 0}%` }"
        ></div>
      </div>
    </div>

    <template v-if="!unavailableMessage">
      <div class="flex flex-wrap items-end justify-between gap-2 border-t border-gray-200 pt-3 dark:border-gray-800">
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

      <div v-if="filteredFrames.length" class="flex justify-end">
        <button
          type="button"
          class="inline-flex items-center gap-1 text-xs font-medium text-gray-600 hover:text-gray-900 dark:text-gray-300 dark:hover:text-gray-100"
          :aria-expanded="framesExpanded"
          @click="framesExpanded = !framesExpanded"
        >
          <ChevronUpIcon v-if="framesExpanded" class="size-3.5" aria-hidden="true" />
          <ChevronDownIcon v-else class="size-3.5" aria-hidden="true" />
          {{ framesExpanded ? 'Collapse' : 'Expand' }}
        </button>
      </div>
      <CanFrameTerminal
        :frames="visibleFrames"
        :nodes="nodes"
        :compact="!framesExpanded"
        aria-label="Buffered CAN frames"
        :empty-text="emptyText"
      />
    </template>
  </div>
</template>
