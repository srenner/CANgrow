<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import type { NodePublic } from '@/api/types.gen'
import type { CanBusFrame } from '@/composables/useCanBusStream'
import { formatCanId, formatFrameTime } from '@/util/canTelemetry'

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

function senderLabel(frame: CanBusFrame): string {
  if (frame.direction === 'tx') return 'Farm'
  const { frameClass, nodeField, subtype } = parseCanId(frame.can_id)
  if (frameClass === 0 && subtype === 1) {
    const tokenHash = nodeField.toString(16).toUpperCase().padStart(4, '0')
    return `New node (token ${tokenHash})`
  }
  const node = (props.nodes ?? []).find((item) => item.node_id === nodeField)
  if (node) return node.name || node.hardware_uid
  return `Unknown node ${nodeField}`
}

function formatData(data: string): string {
  return (data.match(/.{1,2}/g) ?? []).join(' ')
}

function dataLength(frame: CanBusFrame): number {
  return Math.floor(frame.data.length / 2)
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
        class="flex gap-3 whitespace-nowrap"
        :class="frameStripeClass(frame)"
      >
        <span class="text-gray-500">{{ formatFrameTime(frame.timestamp) }}</span>
        <span
          class="w-5 font-semibold"
          :class="frame.direction === 'rx' ? 'text-sky-400' : 'text-amber-400'"
        >
          {{ frame.direction.toUpperCase() }}
        </span>
        <span
          class="w-40 shrink-0 truncate font-semibold text-amber-200"
          :title="senderLabel(frame)"
        >
          {{ senderLabel(frame) }}
        </span>
        <span class="text-gray-200">{{ formatCanId(frame.can_id) }}</span>
        <span class="text-gray-500">[{{ dataLength(frame) }}]</span>
        <span class="text-gray-100">{{ formatData(frame.data) }}</span>
        <span class="text-emerald-300">{{ frame.label }}</span>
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
