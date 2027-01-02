<script setup lang="ts">
import { computed } from 'vue';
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
  </div>
</template>
