<script setup lang="ts">
import { computed } from 'vue'
import type { NodePublic } from '@/api/types.gen'
import { firmwareVersionLabel, protocolVersionLabel } from '@/util/canTelemetry'
import { formatDateTime } from '@/util/dates'
import { nodeTypeLabel } from '@/util/nodes'

defineOptions({ name: 'FirmwareWidget' })

const props = defineProps<{
  nodes: NodePublic[]
}>()

const reported = computed(() => props.nodes.filter((node) => node.firmware_version != null).length)

const unknown = computed(() => props.nodes.length - reported.value)

const mixedTypes = computed(() => {
  const versionsByType = new Map<string, Set<number>>()
  for (const node of props.nodes) {
    if (node.firmware_version == null) continue
    const set = versionsByType.get(node.node_type) ?? new Set<number>()
    set.add(node.firmware_version)
    versionsByType.set(node.node_type, set)
  }
  return Array.from(versionsByType.entries())
    .filter(([, versions]) => versions.size > 1)
    .map(([nodeType]) => nodeTypeLabel(nodeType))
})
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

    <div
      v-if="nodes.length"
      class="overflow-x-auto rounded-md border border-gray-200 dark:border-gray-800"
    >
      <table class="min-w-full text-left text-sm">
        <thead class="bg-gray-50 text-xs text-gray-500 dark:bg-gray-800 dark:text-gray-400">
          <tr>
            <th scope="col" class="px-3 py-2 font-medium">Node</th>
            <th scope="col" class="px-3 py-2 font-medium">Type</th>
            <th scope="col" class="px-3 py-2 font-medium">CAN node</th>
            <th scope="col" class="px-3 py-2 font-medium">Firmware</th>
            <th scope="col" class="px-3 py-2 font-medium">Protocol</th>
            <th scope="col" class="px-3 py-2 font-medium">Reported</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-100 dark:divide-gray-800">
          <tr v-for="node in nodes" :key="node.id">
            <td class="px-3 py-2 font-medium text-gray-900 dark:text-gray-100">
              {{ node.name || node.hardware_uid }}
            </td>
            <td class="whitespace-nowrap px-3 py-2 text-gray-600 dark:text-gray-400">
              {{ nodeTypeLabel(node.node_type) }}
            </td>
            <td class="px-3 py-2 tabular-nums text-gray-600 dark:text-gray-400">
              {{ node.node_id ?? '—' }}
            </td>
            <td
              class="px-3 py-2 font-medium"
              :class="
                node.firmware_version == null
                  ? 'text-gray-500 dark:text-gray-400'
                  : 'text-gray-900 dark:text-gray-100'
              "
            >
              {{ firmwareVersionLabel(node) }}
            </td>
            <td class="px-3 py-2 text-gray-600 dark:text-gray-400">
              {{ protocolVersionLabel(node) }}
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
    <p v-else class="text-sm text-gray-500 dark:text-gray-400">
      No nodes to report firmware for yet.
    </p>

    <p class="text-xs text-gray-500 dark:text-gray-400">
      Nodes report firmware in VERSION frames. A node that has not sent VERSION since firmware
      reporting was added shows Not reported. Mixed versions are informational, not an update
      warning.
    </p>
  </div>
</template>
