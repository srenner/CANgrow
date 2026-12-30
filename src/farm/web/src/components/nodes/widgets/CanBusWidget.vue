<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import {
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
      <CanFrameTerminal
        :frames="frames"
        :nodes="nodes"
        aria-label="Buffered CAN frames"
        empty-text="No CAN frames received yet."
      />
      <div class="flex items-center justify-end gap-2">
        <button
          type="button"
          class="inline-flex items-center justify-center rounded-md border border-gray-300 p-1.5 text-gray-700 hover:bg-gray-50 dark:border-gray-700 dark:text-gray-200 dark:hover:bg-gray-800"
          :title="paused ? 'Resume' : 'Pause'"
          :aria-label="paused ? 'Resume' : 'Pause'"
          @click="emit('toggle-pause')"
        >
          <PlayIcon v-if="paused" class="size-4" aria-hidden="true" />
          <PauseIcon v-else class="size-4" aria-hidden="true" />
        </button>
        <button
          type="button"
          class="inline-flex items-center justify-center rounded-md border border-gray-300 p-1.5 text-gray-700 hover:bg-gray-50 dark:border-gray-700 dark:text-gray-200 dark:hover:bg-gray-800"
          title="Clear"
          aria-label="Clear"
          @click="emit('clear')"
        >
          <TrashIcon class="size-4" aria-hidden="true" />
        </button>
      </div>
    </template>
  </div>
</template>
