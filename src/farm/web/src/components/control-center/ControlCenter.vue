<script setup lang="ts">
import type {
  EnvironmentPublic,
  NodePublic,
  PlantPublic,
  SystemStatusPublic,
} from '@/api/types.gen';
import CanBusTerminal from '@/components/control-center/CanBusTerminal.vue';
import NodeDiagram from '@/components/dashboard/NodeDiagram.vue';
import type { EnvironmentContents } from '@/util/environmentContents';

defineOptions({ name: 'ControlCenter' });

defineProps<{
  nodes: NodePublic[];
  environments: EnvironmentPublic[];
  plants: PlantPublic[];
  environmentContents: Map<number, EnvironmentContents>;
  serviceStatus?: SystemStatusPublic | null;
  serviceStatusError?: string | null;
  busy?: boolean;
  actionError?: string | null;
}>();

const emit = defineEmits<{
  'place-plant': [node: NodePublic, environmentId: number];
  'create-environment': [node: NodePublic];
}>();

function onPlacePlant(node: NodePublic, environmentId: number): void {
  emit('place-plant', node, environmentId);
}

function onCreateEnvironment(node: NodePublic): void {
  emit('create-environment', node);
}
</script>

<template>
  <section
    aria-labelledby="control-center-heading"
    class="space-y-4 rounded-lg border border-gray-200 bg-white p-4 shadow-sm dark:border-gray-800 dark:bg-gray-900"
  >
    <h2
      id="control-center-heading"
      class="text-sm font-semibold tracking-wide text-gray-600 uppercase dark:text-gray-300"
    >
      Control center
    </h2>

    <NodeDiagram
      :nodes="nodes"
      :environments="environments"
      :plants="plants"
      :environment-contents="environmentContents"
      :service-status="serviceStatus"
      :service-status-error="serviceStatusError"
      :busy="busy"
      :action-error="actionError"
      @place-plant="onPlacePlant"
      @create-environment="onCreateEnvironment"
    />

    <CanBusTerminal
      :service-status="serviceStatus"
      :service-status-error="serviceStatusError"
    />
  </section>
</template>
