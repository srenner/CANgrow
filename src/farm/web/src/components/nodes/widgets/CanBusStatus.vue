<script setup lang="ts">
import type { CanBusSummary } from '@/api/types.gen'
import { formatAge } from '@/util/canTelemetry'

defineOptions({ name: 'CanBusStatus' })

defineProps<{
  summary: CanBusSummary | null
  paused: boolean
  unavailableMessage: string | null
  summaryError: string | null
}>()
</script>

<template>
  <p v-if="unavailableMessage" class="text-sm text-gray-500 dark:text-gray-400">
    {{ unavailableMessage }}
  </p>
  <div v-else class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
    <span class="inline-flex items-center gap-1.5 whitespace-nowrap">
      <span class="size-2 rounded-full bg-emerald-500" aria-hidden="true"></span>
      <span class="font-medium text-gray-900 dark:text-gray-100">Online</span>
    </span>
    <span class="whitespace-nowrap tabular-nums text-gray-600 dark:text-gray-400">
      {{ summary ? `${summary.frames_per_second.toFixed(1)} frames/s` : '— frames/s' }}
    </span>
    <span class="whitespace-nowrap tabular-nums text-gray-600 dark:text-gray-400">
      {{ summary ? `${summary.buffered_frames} buffered` : '— buffered' }}
    </span>
    <span class="whitespace-nowrap text-gray-600 dark:text-gray-400">
      Last frame {{ formatAge(summary?.last_frame_age_ms) }}
    </span>
    <span v-if="paused" class="font-medium text-amber-700 dark:text-amber-400">Paused</span>
    <span v-if="summaryError" class="text-amber-700 dark:text-amber-400">{{ summaryError }}</span>
  </div>
</template>
