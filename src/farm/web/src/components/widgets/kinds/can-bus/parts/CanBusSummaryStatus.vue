<script setup lang="ts">
import type { CanBusSummary } from '@/api/types.gen'
import { formatAge } from '@/util/canTelemetry'

defineOptions({ name: 'CanBusSummaryStatus' })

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
  <div v-else class="contents">
    <span class="whitespace-nowrap tabular-nums text-gray-600 dark:text-gray-400">
      {{ summary ? `${summary.frames_per_second.toFixed(1)} frames/s` : '— frames/s' }}
    </span>
    <span
      v-if="(summary?.last_frame_age_ms ?? 0) >= 2000"
      class="whitespace-nowrap text-gray-600 dark:text-gray-400"
    >
      Last frame {{ formatAge(summary?.last_frame_age_ms) }}
    </span>
    <span v-if="paused" class="font-medium text-amber-700 dark:text-amber-400">Paused</span>
    <span v-if="summaryError" class="text-amber-700 dark:text-amber-400">{{ summaryError }}</span>
  </div>
</template>
