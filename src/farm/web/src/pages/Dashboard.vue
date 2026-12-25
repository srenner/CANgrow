<script setup lang="ts">
import NodeDiagram from '@/components/dashboard/NodeDiagram.vue';
import { useDashboardData } from '@/composables/useDashboardData';

defineOptions({ name: 'Dashboard' });

const {
  environments,
  plants,
  nodes,
  environmentContents,
  environmentError,
  liveError,
  actionBusy,
  actionError,
  placePlant,
  createEnvironment,
} = useDashboardData();
</script>

<template>
  <div class="mx-auto w-full max-w-5xl space-y-4 px-4 py-6">
    <p v-if="environmentError" class="text-xs text-red-700 dark:text-red-300">
      {{ environmentError }}
    </p>
    <p v-if="liveError" class="text-xs text-amber-700 dark:text-amber-400">
      {{ liveError }}
    </p>

    <NodeDiagram
      :nodes="nodes"
      :environments="environments"
      :plants="plants"
      :environment-contents="environmentContents"
      :busy="actionBusy"
      :action-error="actionError"
      @place-plant="placePlant"
      @create-environment="createEnvironment"
    />
  </div>
</template>

<style scoped></style>
