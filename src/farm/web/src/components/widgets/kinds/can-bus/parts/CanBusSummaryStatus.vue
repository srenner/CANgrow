<script setup lang="ts">
import { computed } from 'vue'
import type { CanBusSummary } from '@/api/types.gen'
import BandwidthBlocks from '@/components/widgets/BandwidthBlocks.vue'
import StatusChip from '@/components/widgets/StatusChip.vue'
import { formatAge } from '@/util/canTelemetry'

defineOptions({ name: 'CanBusSummaryStatus' })

const props = defineProps<{
  summary: CanBusSummary | null
  paused: boolean
  unavailableMessage: string | null
  summaryError: string | null
}>()


const frameRateLabel = computed(() =>
  props.summary
    ? `${props.summary.frames_per_second.toFixed(1)} fps`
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
        <BandwidthBlocks :fps="summary?.frames_per_second" />
        {{ summary ? `${summary.frames_per_second.toFixed(1)} fps` : '— fps' }}
      </StatusChip>
      <StatusChip v-if="(summary?.last_frame_age_ms ?? 0) >= 2000">
        Last frame {{ formatAge(summary?.last_frame_age_ms) }}
      </StatusChip>
      <StatusChip v-if="paused" tone="warning">Paused</StatusChip>
      <StatusChip v-if="summaryError" tone="warning">{{ summaryError }}</StatusChip>
    </template>
  </div>
</template>
