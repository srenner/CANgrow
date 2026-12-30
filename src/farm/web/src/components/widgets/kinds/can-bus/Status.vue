<script setup lang="ts">
import NodeMapStatus from '@/components/widgets/kinds/can-bus/parts/NodeMapStatus.vue';
import CanBusStatusView from '@/components/widgets/kinds/can-bus/parts/CanBusSummaryStatus.vue';
import type { CanBusStatusData } from '@/components/widgets/data/types';

defineOptions({ name: 'CanBusStatus' });

defineProps<{
  data: CanBusStatusData;
}>();
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
    <NodeMapStatus
      :nodes="data.nodes"
      :system-status="data.systemStatus"
      :system-status-error="data.systemStatusError"
      :nodes-error="data.nodesError"
    />
    <CanBusStatusView
      :summary="data.summary"
      :paused="data.paused"
      :unavailable-message="data.unavailableMessage"
      :summary-error="data.summaryError"
    />
  </div>
</template>
