<script setup lang="ts">
import { computed } from 'vue';
import NodeMapStatus from '@/components/widgets/kinds/can-bus/parts/NodeMapStatus.vue';
import CanBusStatusView from '@/components/widgets/kinds/can-bus/parts/CanBusSummaryStatus.vue';
import { useDashboardLive } from '@/composables/useDashboardLive';
import { canBusUnavailableMessage } from '@/util/canBus';

defineOptions({ name: 'CanBusStatus' });

const { systemStatus, canSummary, canFramesPaused, errors } = useDashboardLive([
  'system-status',
  'can-summary',
]);

const unavailableMessage = computed(() =>
  canBusUnavailableMessage(
    systemStatus.value,
    errors.value['system-status'] ?? null,
  ),
);
const summaryError = computed(() => errors.value['can-summary'] ?? null);
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
    <NodeMapStatus />
    <CanBusStatusView
      :summary="canSummary"
      :paused="canFramesPaused"
      :unavailable-message="unavailableMessage"
      :summary-error="summaryError"
    />
  </div>
</template>
