<script setup lang="ts">
import { computed } from 'vue'
import type { CanNodeStats, NodePublic } from '@/api/types.gen'
import { connectivityMeta, nodeConnectivity } from '@/util/nodes'
import { firmwareVersionLabel } from '@/util/canTelemetry'

defineOptions({ name: 'NodeStatus' })

const props = defineProps<{
  node: NodePublic
  stats: CanNodeStats | null
  statsError: string | null
  canUnavailable: string | null
}>()

const connectivity = computed(() => connectivityMeta(nodeConnectivity(props.node.last_seen_at)))

const trafficLabel = computed(() => {
  if (props.canUnavailable) return props.canUnavailable
  if (props.statsError) return 'CAN stats unavailable'
  if (!props.stats) return 'No CAN traffic'
  if (props.stats.stale) return 'CAN stats stale'
  return `RX ${props.stats.rx_frames} · TX ${props.stats.tx_frames} · ${props.stats.frames_per_second.toFixed(1)} fps`
})
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-gray-600 dark:text-gray-400">
    <span
      class="inline-flex items-center rounded-full px-2 py-0.5 font-medium"
      :class="connectivity.badgeClass"
    >
      {{ connectivity.label }}
    </span>
    <span class="whitespace-nowrap"> CAN {{ node.node_id ?? '—' }} </span>
    <span class="whitespace-nowrap"> FW {{ firmwareVersionLabel(node) }} </span>
    <span class="whitespace-nowrap tabular-nums">
      {{ trafficLabel }}
    </span>
  </div>
</template>
