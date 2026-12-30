<script setup lang="ts">
import { computed } from 'vue'
import type { CanBusSummary } from '@/api/types.gen'
import StatusChip from '@/components/widgets/StatusChip.vue'
import { formatAge } from '@/util/canTelemetry'

defineOptions({ name: 'CanBusSummaryStatus' })

const props = defineProps<{
  summary: CanBusSummary | null
  paused: boolean
  unavailableMessage: string | null
  summaryError: string | null
}>()

const SIGNAL_THRESHOLDS = [1, 2, 4, 8, 16, 32]
const SIGNAL_BLOCKS = SIGNAL_THRESHOLDS.length

const signalLevel = computed(() => {
  const fps = props.summary?.frames_per_second ?? 0
  return SIGNAL_THRESHOLDS.filter((threshold) => fps >= threshold).length
})


const frameRateLabel = computed(() =>
  props.summary
    ? `${props.summary.frames_per_second.toFixed(1)} frames/s`
    : 'Frame rate unavailable',
)
</script>

<template>
  <div class="contents">
    <StatusChip v-if="unavailableMessage" tone="warning">
      {{ unavailableMessage }}
    </StatusChip>
    <template v-else>
      <StatusChip :aria-label="frameRateLabel" :title="frameRateLabel">
        <span class="-translate-y-px inline-flex shrink-0 items-center gap-0.5" aria-hidden="true">
          <span
            v-for="index in SIGNAL_BLOCKS"
            :key="index"
            class="h-3 w-1 rounded-[1px] transition-colors duration-300"
            :class="
              index <= signalLevel
                ? 'bg-emerald-500 dark:bg-emerald-400'
                : 'bg-gray-300 dark:bg-gray-600'
            "
          ></span>
        </span>
        {{ summary ? `${summary.frames_per_second.toFixed(1)} frames/s` : '— frames/s' }}
      </StatusChip>
      <StatusChip v-if="(summary?.last_frame_age_ms ?? 0) >= 2000">
        Last frame {{ formatAge(summary?.last_frame_age_ms) }}
      </StatusChip>
      <StatusChip v-if="paused" tone="warning">Paused</StatusChip>
      <StatusChip v-if="summaryError" tone="warning">{{ summaryError }}</StatusChip>
    </template>
  </div>
</template>
