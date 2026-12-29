<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { ClipboardIcon, PauseIcon, PlayIcon, TrashIcon } from '@heroicons/vue/24/outline';
import CanFrameTerminal from '@/components/can/CanFrameTerminal.vue';
import type { CanBusFrame } from '@/composables/useCanBusStream';
import {
  useDashboardLive,
  type DashboardTopic,
} from '@/composables/useDashboardLive';
import { canBusUnavailableMessage } from '@/util/canBus';

defineOptions({ name: 'CanBusTerminal' });

const topics = ref<DashboardTopic[]>(['system-status', 'nodes']);
const {
  systemStatus,
  nodes,
  errors,
  canFrames: frames,
  canFramesPaused: paused,
  toggleCanFramesPaused,
  clearCanFrames,
} = useDashboardLive(topics);

const serviceStatusError = computed(() => errors.value['system-status'] ?? null);
const unavailableMessage = computed(() =>
  canBusUnavailableMessage(
    systemStatus.value,
    serviceStatusError.value,
  ),
);

watch(
  unavailableMessage,
  (message) => {
    topics.value =
      message === null
        ? ['system-status', 'can-frames', 'nodes']
        : ['system-status'];
  },
  { immediate: true },
);

function togglePause(): void {
  toggleCanFramesPaused();
}

function clear(): void {
  clearCanFrames();
}

function formatTimestamp(ms: number): string {
  const date = new Date(ms);
  const hh = String(date.getHours()).padStart(2, '0');
  const mm = String(date.getMinutes()).padStart(2, '0');
  const ss = String(date.getSeconds()).padStart(2, '0');
  const millis = String(date.getMilliseconds()).padStart(3, '0');
  return `${hh}:${mm}:${ss}.${millis}`;
}

function formatCanId(canId: number): string {
  return `0x${canId.toString(16).toUpperCase().padStart(8, '0')}`;
}

function parseCanId(canId: number): {
  frameClass: number;
  nodeField: number;
  subtype: number;
} {
  const id = canId >>> 0;
  return {
    frameClass: (id >>> 22) & 0xf,
    nodeField: (id >>> 6) & 0xffff,
    subtype: id & 0x3f,
  };
}

function senderLabel(frame: CanBusFrame): string {
  if (frame.direction === 'tx') return 'Farm';
  const { frameClass, nodeField, subtype } = parseCanId(frame.can_id);
  if (frameClass === 0 && subtype === 1) {
    const tokenHash = nodeField.toString(16).toUpperCase().padStart(4, '0');
    return `New node (token ${tokenHash})`;
  }
  const node = (nodes.value ?? []).find((item) => item.node_id === nodeField);
  if (node) return node.name || node.hardware_uid;
  return `Unknown node ${nodeField}`;
}

function formatData(data: string): string {
  return (data.match(/.{1,2}/g) ?? []).join(' ');
}

function dataLength(frame: CanBusFrame): number {
  return Math.floor(frame.data.length / 2);
}

function formatFrame(frame: CanBusFrame): string {
  return [
    formatTimestamp(frame.timestamp),
    frame.direction.toUpperCase(),
    senderLabel(frame),
    formatCanId(frame.can_id),
    `[${dataLength(frame)}]`,
    formatData(frame.data),
    frame.label,
  ].join(' ');
}

async function copyFrames(): Promise<void> {
  const text = frames.value.map(formatFrame).join('\n');
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    // Clipboard can be unavailable in insecure or restricted contexts.
  }
}
</script>

<template>
  <div>
    <p v-if="unavailableMessage" class="text-sm text-gray-500 dark:text-gray-400">
      {{ unavailableMessage }}
    </p>

    <template v-else>
      <CanFrameTerminal
        :frames="frames"
        :nodes="nodes"
        aria-label="CAN bus frames"
        empty-text="Waiting for CAN frames…"
      />

      <div class="mt-1.5 flex items-center justify-end gap-1">
        <button
          type="button"
          class="btn btn-ghost btn-sm btn-square text-gray-600 dark:text-gray-300"
          title="Copy to clipboard"
          aria-label="Copy to clipboard"
          :disabled="!frames.length"
          @click="copyFrames"
        >
          <ClipboardIcon class="size-4" />
        </button>
        <button
          type="button"
          class="btn btn-ghost btn-sm btn-square text-gray-600 dark:text-gray-300"
          :title="paused ? 'Resume' : 'Pause'"
          :aria-label="paused ? 'Resume' : 'Pause'"
          :aria-pressed="paused"
          @click="togglePause"
        >
          <PlayIcon v-if="paused" class="size-4" />
          <PauseIcon v-else class="size-4" />
        </button>
        <button
          type="button"
          class="btn btn-ghost btn-sm btn-square text-gray-600 dark:text-gray-300"
          title="Clear"
          aria-label="Clear"
          @click="clear"
        >
          <TrashIcon class="size-4" />
        </button>
      </div>
    </template>
  </div>
</template>
