<script setup lang="ts">
import { computed } from 'vue';
import StatusChip from '@/components/widgets/StatusChip.vue';
import NodeMapStatus from '@/components/widgets/kinds/can-bus/parts/NodeMapStatus.vue';
import WidgetStatusBar from '@/components/widgets/WidgetStatusBar.vue';
import { useDashboardLive } from '@/composables/useDashboardLive';
import { getServiceStatusBadge } from '@/util/serviceStatus';

defineOptions({ name: 'NodeMapStatusView' });

const { systemStatus, errors } = useDashboardLive(['system-status']);

const farmBadge = computed(() =>
  getServiceStatusBadge(systemStatus.value, errors.value['system-status'] ?? null),
);

const farmTone = computed(() => {
  if (farmBadge.value.tone === 'online') return 'success';
  if (farmBadge.value.tone === 'offline') return 'danger';
  return 'neutral';
});
</script>

<template>
  <WidgetStatusBar>
    <StatusChip :tone="farmTone" :dot="farmTone === 'neutral'">
      {{ farmBadge.label }}
    </StatusChip>
    <NodeMapStatus />
  </WidgetStatusBar>
</template>
