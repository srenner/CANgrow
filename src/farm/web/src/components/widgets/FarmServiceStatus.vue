<script setup lang="ts">
import { computed } from 'vue';
import StatusChip from '@/components/widgets/StatusChip.vue';
import { useDashboardLive } from '@/composables/useDashboardLive';
import { getServiceStatusBadge } from '@/util/serviceStatus';

defineOptions({ name: 'FarmServiceStatus' });

const { systemStatus, errors } = useDashboardLive(['system-status']);

const serviceStatusError = computed(
  () => errors.value['system-status'] ?? null,
);
const badge = computed(() =>
  getServiceStatusBadge(systemStatus.value, serviceStatusError.value),
);
const badgeTone = computed(() => {
  if (badge.value.tone === 'online') return 'success';
  if (badge.value.tone === 'offline') return 'danger';
  return 'neutral';
});
</script>

<template>
  <StatusChip
    :tone="badgeTone"
    :dot="badgeTone === 'neutral'"
    :title="serviceStatusError ?? undefined"
  >
    {{ badge.label }}
  </StatusChip>
  <StatusChip v-if="serviceStatusError" tone="warning">
    {{ serviceStatusError }}
  </StatusChip>
</template>
