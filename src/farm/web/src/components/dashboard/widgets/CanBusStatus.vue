<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import {
  useDashboardLive,
  type DashboardTopic,
} from '@/composables/useDashboardLive';
import { canBusUnavailableMessage } from '@/util/canBus';

defineOptions({ name: 'CanBusStatus' });

const topics = ref<DashboardTopic[]>(['system-status']);
const { systemStatus, canSummary: summary, errors } = useDashboardLive(topics);

const serviceStatusError = computed(() => errors.value['system-status'] ?? null);
const unavailableMessage = computed(() =>
  canBusUnavailableMessage(systemStatus.value, serviceStatusError.value),
);

watch(
  unavailableMessage,
  (message) => {
    topics.value =
      message === null ? ['system-status', 'can-summary'] : ['system-status'];
  },
  { immediate: true },
);

const summaryError = computed(() => errors.value['can-summary'] ?? null);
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
    <span v-if="summaryError" class="text-amber-700 dark:text-amber-400">{{ summaryError }}</span>
  </div>
</template>
