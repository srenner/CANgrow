<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import type { CanBusSummary, SystemStatusPublic } from '@/api/types.gen';
import { Live as LiveService } from '@/api/sdk.gen';
import { apiErrorMessage } from '@/util/apiError';
import { canBusUnavailableMessage } from '@/util/canBus';

defineOptions({ name: 'CanBusStatus' });

const props = defineProps<{
  serviceStatus?: SystemStatusPublic | null;
  serviceStatusError?: string | null;
}>();

const SUMMARY_POLL_INTERVAL_MS = 3000;

const summary = ref<CanBusSummary | null>(null);
const error = ref<string | null>(null);
const unavailableMessage = computed(() =>
  canBusUnavailableMessage(props.serviceStatus, props.serviceStatusError),
);

let timer: number | null = null;
let inFlight = false;

async function refresh(): Promise<void> {
  if (inFlight || unavailableMessage.value !== null) return;
  inFlight = true;
  try {
    const { data, error: requestError } = await LiveService.getLiveCanBusSummary();
    if (requestError) throw requestError;
    summary.value = data ?? null;
    error.value = null;
  } catch (err) {
    error.value = apiErrorMessage(err, 'CAN bus summary unavailable');
  } finally {
    inFlight = false;
  }
}

function stop(): void {
  if (timer !== null) {
    window.clearInterval(timer);
    timer = null;
  }
}

function start(): void {
  if (timer !== null || unavailableMessage.value !== null || document.hidden) return;
  void refresh();
  timer = window.setInterval(() => {
    void refresh();
  }, SUMMARY_POLL_INTERVAL_MS);
}

function handleVisibilityChange(): void {
  if (document.hidden) stop();
  else start();
}

watch(unavailableMessage, (message) => {
  if (message !== null) {
    stop();
  } else {
    start();
  }
});

onMounted(() => {
  document.addEventListener('visibilitychange', handleVisibilityChange);
  start();
});

onBeforeUnmount(() => {
  document.removeEventListener('visibilitychange', handleVisibilityChange);
  stop();
});

const ageLabel = computed(() => {
  const age = summary.value?.last_frame_age_ms;
  if (age == null) return null;
  if (age < 1000) return `${age} ms ago`;
  return `${(age / 1000).toFixed(1)} s ago`;
});
</script>

<template>
  <p v-if="unavailableMessage" class="text-sm text-gray-500 dark:text-gray-400">
    {{ unavailableMessage }}
  </p>
  <div v-else class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
    <span v-if="summary?.last_frame" class="inline-flex items-center gap-1.5 whitespace-nowrap">
      <span class="text-gray-500 dark:text-gray-400">Last frame</span>
      <span class="font-semibold text-gray-900 dark:text-gray-100">{{ summary.last_frame.label }}</span>
      <span v-if="ageLabel" class="text-gray-500 dark:text-gray-400">· {{ ageLabel }}</span>
    </span>
    <span v-else class="text-gray-500 dark:text-gray-400">No frames yet</span>
    <span v-if="summary" class="whitespace-nowrap tabular-nums text-gray-600 dark:text-gray-400">
      {{ summary.frames_per_second.toFixed(1) }} frames/s
    </span>
    <span v-if="error" class="text-amber-700 dark:text-amber-400">{{ error }}</span>
  </div>
</template>
