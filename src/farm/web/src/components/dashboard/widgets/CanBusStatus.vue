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
    <span v-if="summaryError" class="text-amber-700 dark:text-amber-400">{{ summaryError }}</span>
  </div>
</template>
