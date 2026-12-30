<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import NodeMapFullView from '@/components/dashboard/widgets/NodeMapFullView.vue';
import CanBusWidget from '@/components/nodes/widgets/CanBusWidget.vue';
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
  canSummary: summary,
  canFrames: frames,
  canFramesPaused: paused,
  errors,
  toggleCanFramesPaused,
  clearCanFrames,
} = useDashboardLive(topics);

const serviceStatusError = computed(() => errors.value['system-status'] ?? null);
const unavailableMessage = computed(() =>
  canBusUnavailableMessage(systemStatus.value, serviceStatusError.value),
);

watch(
  unavailableMessage,
  (message) => {
    topics.value =
      message === null
        ? ['system-status', 'nodes', 'can-summary', 'can-frames']
        : ['system-status'];
  },
  { immediate: true },
);

const summaryError = computed(() => errors.value['can-summary'] ?? null);
</script>

<template>
  <div class="space-y-3 pt-3">
    <CanBusWidget
      :summary="summary"
      :system-status="systemStatus"
      :frames="frames"
      :nodes="nodes ?? []"
      :paused="paused"
      :unavailable-message="unavailableMessage"
      :summary-error="summaryError"
      @toggle-pause="toggleCanFramesPaused"
      @clear="clearCanFrames"
    />
    <section
      aria-labelledby="can-bus-node-map-heading"
      class="border-t border-gray-200 pt-3 dark:border-gray-800"
    >
      <h4
        id="can-bus-node-map-heading"
        class="text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400"
      >
        Node map
      </h4>
      <NodeMapFullView />
    </section>
  </div>
</template>
