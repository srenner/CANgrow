<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import type { NodePublic } from '@/api/types.gen'
import type { CanBusFrame } from '@/composables/useCanBusStream'
import { formatFrameTime } from '@/util/canTelemetry'

defineOptions({ name: 'CanFrameTerminal' })

const props = withDefaults(
  defineProps<{
    frames: CanBusFrame[]
    nodes?: NodePublic[] | null
    emptyText?: string
    ariaLabel?: string
    compact?: boolean
  }>(),
  {
    nodes: null,
    emptyText: 'Waiting for CAN frames…',
    ariaLabel: 'CAN frames',
    compact: false,
  },
)

const scrollEl = ref<HTMLDivElement | null>(null)
const following = ref(true)

// Keep stripe parity attached to each frame object so trimming old frames
// doesn't flip the striping of every remaining row while the list scrolls.
const frameStripes = new WeakMap<CanBusFrame, boolean>()
let nextStriped = false

function frameStripeClass(frame: CanBusFrame): string {
  let striped = frameStripes.get(frame)
  if (striped === undefined) {
    striped = nextStriped
    nextStriped = !nextStriped
    frameStripes.set(frame, striped)
  }
  return striped ? 'bg-white/[0.02]' : ''
}

function scrollToBottom(): void {
  const el = scrollEl.value
  if (el) el.scrollTop = el.scrollHeight
}

watch(
  () => [props.frames.length, props.frames[props.frames.length - 1]] as const,
  async () => {
    if (!following.value) return
    await nextTick()
    scrollToBottom()
  },
)

function onScroll(): void {
  const el = scrollEl.value
  if (!el) return
  following.value = el.scrollHeight - el.scrollTop - el.clientHeight < 8
}

function followTail(): void {
  following.value = true
  void nextTick(() => scrollToBottom())
}

function priorityOf(canId: number): number {
  return (canId >>> 26) & 0x7
}

function parseCanId(canId: number): {
  frameClass: number
  nodeField: number
  subtype: number
} {
  const id = canId >>> 0
  return {
    frameClass: (id >>> 22) & 0xf,
    nodeField: (id >>> 6) & 0xffff,
    subtype: id & 0x3f,
  }
}

function frameNode(frame: CanBusFrame): NodePublic | undefined {
  const nodes = props.nodes ?? []
  if (frame.node_record_id != null) {
    const byRecord = nodes.find((item) => item.id === frame.node_record_id)
    if (byRecord) return byRecord
  }
  const { nodeField } = parseCanId(frame.can_id)
  return nodes.find((item) => item.node_id === nodeField)
}

function nodeUidLabel(frame: CanBusFrame): string {
  return frameNode(frame)?.hardware_uid ?? '—'
}

function frameSummary(frame: CanBusFrame): string {
  return frame.summary?.trim() ? frame.summary : '—'
}
</script>

<template>
  <div class="relative">
    <div
      ref="scrollEl"
      role="log"
      :aria-label="ariaLabel"
      aria-live="off"
      :class="[
        'overflow-auto rounded-md bg-gray-950 p-3 font-mono text-xs leading-5 text-gray-100',
        compact ? '' : 'h-64',
      ]"
      @scroll="onScroll"
    >
      <p v-if="!frames.length" class="text-gray-500">{{ emptyText }}</p>
      <div
        v-for="(frame, index) in frames"
        :key="index"
        class="grid grid-cols-[6rem_11rem_2rem_22rem_15rem] gap-x-3 whitespace-nowrap"
        :class="frameStripeClass(frame)"
      >
        <span class="text-gray-500 tabular-nums">{{ formatFrameTime(frame.timestamp) }}</span>
        <span class="truncate text-gray-400" :title="nodeUidLabel(frame)">
          {{ nodeUidLabel(frame) }}
        </span>
        <span class="text-gray-400">P{{ priorityOf(frame.can_id) }}</span>
        <span class="truncate text-gray-100" :title="frameSummary(frame)">
          {{ frameSummary(frame) }}
        </span>
        <span class="truncate text-emerald-300" :title="frame.label">
          {{ frame.label }}
        </span>
      </div>
    </div>
    <button
      v-if="!following && frames.length"
      type="button"
      class="btn btn-xs absolute right-3 bottom-3"
      @click="followTail"
    >
      Jump to latest
    </button>
  </div>
</template>
