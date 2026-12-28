<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue';
import type { SystemStatusPublic } from '@/api/types.gen';
import { useCanBusStream, type CanBusFrame } from '@/composables/useCanBusStream';

defineOptions({ name: 'CanBusTerminal' });

const props = defineProps<{
  serviceStatus?: SystemStatusPublic | null;
  serviceStatusError?: string | null;
}>();

const detailsEl = ref<HTMLDetailsElement | null>(null);
const scrollEl = ref<HTMLDivElement | null>(null);
const open = ref(false);
const following = ref(true);

const { frames, revision, connected, paused, connect, disconnect, clear, togglePause } =
  useCanBusStream();

const unavailableMessage = computed<string | null>(() => {
  if (props.serviceStatusError) {
    return 'No CAN channel — farm service unavailable.';
  }
  const status = props.serviceStatus;
  if (!status) return 'Checking farm service…';
  if (status.can_connected === true) return null;
  return status.online ? 'No CAN channel.' : 'No CAN channel — farm service offline.';
});

function onToggle(): void {
  open.value = detailsEl.value?.open ?? false;
}

watch([open, unavailableMessage], ([isOpen, message]) => {
  if (isOpen && message === null) {
    connect();
  } else {
    disconnect();
    if (!isOpen) {
      clear();
      paused.value = false;
      following.value = true;
    }
  }
});

function scrollToBottom(): void {
  const el = scrollEl.value;
  if (el) el.scrollTop = el.scrollHeight;
}

watch(revision, async () => {
  if (!open.value || paused.value || !following.value) return;
  await nextTick();
  scrollToBottom();
});

function onScroll(): void {
  const el = scrollEl.value;
  if (!el) return;
  following.value = el.scrollHeight - el.scrollTop - el.clientHeight < 8;
}

function followTail(): void {
  following.value = true;
  void nextTick(() => scrollToBottom());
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

function formatData(data: string): string {
  return (data.match(/.{1,2}/g) ?? []).join(' ');
}

function dataLength(frame: CanBusFrame): number {
  return Math.floor(frame.data.length / 2);
}
</script>

<template>
  <details
    ref="detailsEl"
    class="border-t border-gray-200 pt-4 dark:border-gray-800"
    @toggle="onToggle"
  >
    <summary
      class="flex cursor-pointer list-none items-center justify-between gap-2 text-sm font-semibold tracking-wide text-gray-600 uppercase select-none dark:text-gray-300"
    >
      <span>CAN bus</span>
      <span v-if="open && connected" class="flex items-center gap-1.5 text-[11px] font-medium text-emerald-600 normal-case dark:text-emerald-400">
        <span class="inline-block size-1.5 rounded-full bg-emerald-500" aria-hidden="true"></span>
        Live
      </span>
    </summary>

    <div v-if="open" class="pt-3">
      <p v-if="unavailableMessage" class="text-sm text-gray-500 dark:text-gray-400">
        {{ unavailableMessage }}
      </p>

      <template v-else>
        <div class="mb-2 flex flex-wrap items-center justify-between gap-2">
          <p class="text-xs text-gray-500 dark:text-gray-400">
            {{ connected ? 'Listening to the CAN bus' : 'Connecting to the CAN bus…' }}
          </p>
          <div class="flex items-center gap-2">
            <button
              type="button"
              class="btn btn-xs btn-outline"
              :aria-pressed="paused"
              @click="togglePause"
            >
              {{ paused ? 'Resume' : 'Pause' }}
            </button>
            <button type="button" class="btn btn-xs btn-outline" @click="clear">Clear</button>
          </div>
        </div>

        <div class="relative">
          <div
            ref="scrollEl"
            role="log"
            aria-label="CAN bus frames"
            aria-live="off"
            class="h-64 overflow-auto rounded-md bg-gray-950 p-3 font-mono text-xs leading-5 text-gray-100"
            @scroll="onScroll"
          >
            <p v-if="!frames.length" class="text-gray-500">
              Waiting for CAN frames…
            </p>
            <div
              v-for="(frame, index) in frames"
              :key="index"
              class="flex gap-3 whitespace-nowrap"
            >
              <span class="text-gray-500">{{ formatTimestamp(frame.timestamp) }}</span>
              <span
                class="w-5 font-semibold"
                :class="frame.direction === 'rx' ? 'text-sky-400' : 'text-amber-400'"
              >
                {{ frame.direction.toUpperCase() }}
              </span>
              <span class="text-gray-200">{{ formatCanId(frame.can_id) }}</span>
              <span class="text-gray-500">[{{ dataLength(frame) }}]</span>
              <span class="text-gray-100">{{ formatData(frame.data) }}</span>
              <span class="text-emerald-300">{{ frame.label }}</span>
            </div>
          </div>
          <button
            v-if="!following && frames.length && !paused"
            type="button"
            class="btn btn-xs absolute right-3 bottom-3"
            @click="followTail"
          >
            Jump to latest
          </button>
        </div>
      </template>
    </div>
  </details>
</template>
