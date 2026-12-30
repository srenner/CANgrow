<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import NodeMapStatus from '@/components/widgets/kinds/can-bus/parts/NodeMapStatus.vue';
import CanBusStatusView from '@/components/widgets/kinds/can-bus/parts/CanBusSummaryStatus.vue';
import {
  useDashboardLive,
  type DashboardTopic,
} from '@/composables/useDashboardLive';
import { canBusUnavailableMessage } from '@/util/canBus';

defineOptions({ name: 'CanBusStatus' });

const topics = ref<DashboardTopic[]>(['system-status']);
const {
  systemStatus,
  canSummary: summary,
  canFramesPaused: paused,
  errors,
} = useDashboardLive(topics);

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
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
    <NodeMapStatus />
    <CanBusStatusView
      :summary="summary"
      :paused="paused"
      :unavailable-message="unavailableMessage"
      :summary-error="summaryError"
    />
  </div>
</template>
