<script setup lang="ts">
import { computed } from 'vue';
import NodeMap from '@/components/widgets/kinds/can-bus/parts/NodeMap.vue';
import CanBusPanel from '@/components/widgets/kinds/can-bus/parts/CanBusPanel.vue';
import { useDashboardLive } from '@/composables/useDashboardLive';
import { canBusUnavailableMessage } from '@/util/canBus';

defineOptions({ name: 'CanBusBody' });

const {
  nodes,
  systemStatus,
  canSummary,
  canFrames,
  canFramesPaused,
  errors,
  toggleCanFramesPaused,
  clearCanFrames,
} = useDashboardLive([
  'system-status',
  'can-summary',
  'nodes',
  'can-frames',
]);

const nodeList = computed(() => nodes.value ?? []);
const unavailableMessage = computed(() =>
  canBusUnavailableMessage(
    systemStatus.value,
    errors.value['system-status'] ?? null,
  ),
);
const summaryError = computed(() => errors.value['can-summary'] ?? null);
</script>

<template>
  <div class="space-y-3 pt-3">
    <CanBusPanel
      :summary="canSummary"
      :system-status="systemStatus"
      :frames="canFrames"
      :nodes="nodeList"
      :paused="canFramesPaused"
      :unavailable-message="unavailableMessage"
      :summary-error="summaryError"
      @toggle-pause="toggleCanFramesPaused()"
      @clear="clearCanFrames()"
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
      <NodeMap />
    </section>
  </div>
</template>
