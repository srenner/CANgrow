<script setup lang="ts">
import { computed } from 'vue';
import { useDashboardLive } from '@/composables/useDashboardLive';
import { nodeConnectivity } from '@/util/nodes';
import { getServiceStatusBadge } from '@/util/serviceStatus';

defineOptions({ name: 'NodeMapStatus' });

const { nodes, systemStatus, errors } = useDashboardLive(['nodes', 'system-status']);

const activeNodes = computed(() => (nodes.value ?? []).filter((node) => node.is_active));

const onlineCount = computed(
  () => activeNodes.value.filter((node) => nodeConnectivity(node.last_seen_at) === 'online').length,
);

const discoveredCount = computed(
  () => activeNodes.value.filter((node) => node.status === 'discovered').length,
);

const serviceStatusError = computed(() => errors.value['system-status'] ?? null);
const liveError = computed(() => serviceStatusError.value ?? errors.value.nodes ?? null);

const badge = computed(() =>
  getServiceStatusBadge(systemStatus.value, serviceStatusError.value),
);

const toneClass = computed(() => {
  if (badge.value.tone === 'online') return 'bg-emerald-500';
  if (badge.value.tone === 'offline') return 'bg-red-500';
  return 'bg-gray-400';
});
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
    <span class="inline-flex items-center gap-1.5 whitespace-nowrap">
      <span class="size-2 rounded-full" :class="toneClass" aria-hidden="true"></span>
      <span class="font-medium text-gray-900 dark:text-gray-100">{{ badge.label }}</span>
    </span>
    <span class="whitespace-nowrap text-gray-600 dark:text-gray-400">
      {{ activeNodes.length }} {{ activeNodes.length === 1 ? 'node' : 'nodes' }} · {{ onlineCount }} online
    </span>
    <span v-if="discoveredCount" class="whitespace-nowrap text-amber-700 dark:text-amber-400">
      {{ discoveredCount }} discovered
    </span>
    <span v-if="nodes !== null && !activeNodes.length" class="text-gray-500 dark:text-gray-400">
      No active nodes yet
    </span>
    <span v-if="liveError" class="text-xs text-amber-700 dark:text-amber-400">{{ liveError }}</span>
  </div>
</template>
