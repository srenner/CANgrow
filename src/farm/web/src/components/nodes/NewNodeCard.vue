<script setup lang="ts">
import { RouterLink } from 'vue-router';
import type { NodePublic } from '@/api/types.gen';
import NodeTypeIcon from '@/components/NodeTypeIcon.vue';

withDefaults(
  defineProps<{
    node: NodePublic;
    draggable?: boolean;
  }>(),
  { draggable: false },
);
</script>

<template>
  <li :draggable="draggable" :class="draggable ? 'cursor-grab active:cursor-grabbing' : ''">
    <RouterLink
      to="/nodes"
      draggable="false"
      class="flex aspect-square flex-col items-center justify-center gap-2 rounded-lg border border-gray-200 bg-gray-50 p-3 text-center shadow-sm transition hover:border-emerald-300 hover:bg-emerald-50 dark:border-gray-800 dark:bg-gray-800/40 dark:hover:border-emerald-700 dark:hover:bg-emerald-950/40"
      :aria-label="`Set up node ${node.name || node.hardware_uid}`"
      :title="`Set up ${node.name || node.hardware_uid}`"
    >
      <NodeTypeIcon :node-type="node.node_type" size="sm" />
      <span class="w-full text-xs leading-tight font-semibold break-all text-gray-900 dark:text-gray-100">
        {{ node.name || node.hardware_uid }}
      </span>
      <span v-if="node.name" class="w-full text-[10px] leading-tight break-all text-gray-500 dark:text-gray-400">
        {{ node.hardware_uid }}
      </span>
    </RouterLink>
  </li>
</template>

<style scoped></style>
