<script setup lang="ts">
import { computed } from 'vue';
import FirmwareReleasesPanel from '@/components/nodes/FirmwareReleasesPanel.vue';
import { useDashboardLive } from '@/composables/useDashboardLive';
import { firmwareVersionLabel } from '@/util/canTelemetry';
import { formatDateTime } from '@/util/dates';
import { nodeTypeLabel } from '@/util/nodes';

defineOptions({ name: 'FirmwareBody' });

const { nodes } = useDashboardLive(['nodes']);
const nodeList = computed(() => nodes.value ?? []);

const reported = computed(() =>
  nodeList.value.filter((node) => node.build_seq != null).length,
);

const unknown = computed(() => nodeList.value.length - reported.value);

const nodeGroups = computed(() => [
  {
    key: 'environment',
    title: 'Environment controllers',
    nodes: nodeList.value.filter((node) => node.node_type === 'environment'),
  },
  {
    key: 'plant',
    title: 'Plant monitors',
    nodes: nodeList.value.filter((node) => node.node_type === 'plant'),
  },
]);

const mixedTypes = computed(() => {
  const versionsByType = new Map<string, Set<string>>();
  for (const node of nodeList.value) {
    if (node.build_seq == null) continue;
    const set = versionsByType.get(node.node_type) ?? new Set<string>();
    set.add(`${node.protocol_version ?? '?'}.${node.build_seq}`);
    versionsByType.set(node.node_type, set);
  }
  return Array.from(versionsByType.entries())
    .filter(([, versions]) => versions.size > 1)
    .map(([nodeType]) => nodeTypeLabel(nodeType));
});
</script>

<template>
  <div class="space-y-3 pt-3">
    <dl class="grid grid-cols-3 gap-2 text-sm">
      <div class="rounded-md bg-gray-50 px-3 py-2 dark:bg-gray-800/60">
        <dt class="text-xs text-gray-500 dark:text-gray-400">Reported</dt>
        <dd class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
          {{ reported }}
        </dd>
      </div>
      <div class="rounded-md bg-gray-50 px-3 py-2 dark:bg-gray-800/60">
        <dt class="text-xs text-gray-500 dark:text-gray-400">Unknown</dt>
        <dd class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
          {{ unknown }}
        </dd>
      </div>
      <div class="rounded-md bg-gray-50 px-3 py-2 dark:bg-gray-800/60">
        <dt class="text-xs text-gray-500 dark:text-gray-400">Mixed version types</dt>
        <dd class="font-semibold text-gray-900 dark:text-gray-100">
          {{ mixedTypes.length }}
        </dd>
      </div>
    </dl>

    <p
      v-if="mixedTypes.length"
      class="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-300"
    >
      Multiple firmware versions are reporting within: {{ mixedTypes.join(', ') }}.
    </p>

    <template v-if="nodeList.length">
      <div v-for="group in nodeGroups" :key="group.key" class="space-y-2">
        <h4 class="text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
          {{ group.title }}
        </h4>
        <p v-if="!group.nodes.length" class="text-sm text-gray-500 dark:text-gray-400">
          No {{ group.key === 'environment' ? 'environment controllers' : 'plant monitors' }} reporting.
        </p>
        <div
          v-else
          class="overflow-x-auto rounded-md border border-gray-200 dark:border-gray-800"
        >
          <table class="min-w-full text-left text-sm">
            <thead class="bg-gray-50 text-xs text-gray-500 dark:bg-gray-800 dark:text-gray-400">
              <tr>
                <th scope="col" class="px-3 py-2 font-medium">Node</th>
                <th scope="col" class="px-3 py-2 font-medium">CAN node</th>
                <th scope="col" class="px-3 py-2 font-medium">Firmware</th>
                <th scope="col" class="px-3 py-2 font-medium">Reported</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-gray-100 dark:divide-gray-800">
              <tr v-for="node in group.nodes" :key="node.id">
                <td class="px-3 py-2 font-medium text-gray-900 dark:text-gray-100">
                  {{ node.name || node.hardware_uid }}
                </td>
                <td class="px-3 py-2 tabular-nums text-gray-600 dark:text-gray-400">
                  {{ node.node_id ?? '—' }}
                </td>
                <td
                  class="px-3 py-2 font-medium"
                  :class="
                    node.build_seq == null
                      ? 'text-gray-500 dark:text-gray-400'
                      : 'text-gray-900 dark:text-gray-100'
                  "
                >
                  {{ firmwareVersionLabel(node) }}
                </td>
                <td class="whitespace-nowrap px-3 py-2 text-gray-600 dark:text-gray-400">
                  {{
                    node.firmware_reported_at != null
                      ? formatDateTime(node.firmware_reported_at)
                      : 'Never'
                  }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </template>
    <p v-else class="text-sm text-gray-500 dark:text-gray-400">
      No nodes to report firmware for yet.
    </p>

    <FirmwareReleasesPanel />
  </div>
</template>
