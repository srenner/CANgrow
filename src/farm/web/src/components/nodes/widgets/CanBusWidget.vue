<script setup lang="ts">
import { computed } from 'vue'
import type { CanBusSummary, SystemStatusPublic } from '@/api/types.gen'
import { formatAge, formatCanId } from '@/util/canTelemetry'

defineOptions({ name: 'CanBusWidget' })

const props = defineProps<{
  summary: CanBusSummary | null
  systemStatus: SystemStatusPublic | null
  unavailableMessage: string | null
  summaryError: string | null
}>()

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

    <p class="text-xs text-gray-500 dark:text-gray-400">
      Online state comes from the farm service heartbeat. Frame rate uses the last five seconds;
      buffered frames reset when the API restarts.
    </p>
  </div>
</template>
