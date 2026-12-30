<script setup lang="ts">
import { computed } from 'vue';
import { useDashboardLive } from '@/composables/useDashboardLive';

defineOptions({ name: 'FirmwareStatus' });

const { nodes } = useDashboardLive(['nodes']);
const nodeList = computed(() => nodes.value ?? []);

const reported = computed(() =>
  nodeList.value.filter((node) => node.firmware_version != null).length,
);

const unknown = computed(() => nodeList.value.length - reported.value);

const mixed = computed(() => {
  const versions = new Map<string, Set<number>>();
  for (const node of nodeList.value) {
    if (node.firmware_version == null) continue;
    const set = versions.get(node.node_type) ?? new Set<number>();
    set.add(node.firmware_version);
    versions.set(node.node_type, set);
  }
  return Array.from(versions.values()).some((set) => set.size > 1);
});
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-gray-600 dark:text-gray-400">
    <span class="tabular-nums"> {{ reported }} reported · {{ unknown }} unknown </span>
    <span v-if="mixed" class="font-medium text-amber-700 dark:text-amber-400">
      Mixed versions by node type
    </span>
  </div>
</template>
