<script setup lang="ts">
import { computed } from 'vue'
import type { NodePublic } from '@/api/types.gen'

defineOptions({ name: 'FirmwareStatus' })

const props = defineProps<{
  nodes: NodePublic[]
}>()

const reported = computed(() => props.nodes.filter((node) => node.firmware_version != null).length)

const unknown = computed(() => props.nodes.length - reported.value)

const mixed = computed(() => {
  const versions = new Map<string, Set<number>>()
  for (const node of props.nodes) {
    if (node.firmware_version == null) continue
    const set = versions.get(node.node_type) ?? new Set<number>()
    set.add(node.firmware_version)
    versions.set(node.node_type, set)
  }
  return Array.from(versions.values()).some((set) => set.size > 1)
})
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-gray-600 dark:text-gray-400">
    <span class="tabular-nums"> {{ reported }} reported · {{ unknown }} unknown </span>
    <span v-if="mixed" class="font-medium text-amber-700 dark:text-amber-400">
      Mixed versions by node type
    </span>
  </div>
</template>
