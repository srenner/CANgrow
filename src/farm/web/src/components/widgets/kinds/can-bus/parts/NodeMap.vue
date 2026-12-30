<script setup lang="ts">
import { computed, ref, shallowRef, watchEffect } from 'vue';
import type {
  EnvironmentPublic,
  NodePublic,
  PlantPublic,
  SystemStatusPublic,
} from '@/api/types.gen';
import {
  Environment as EnvironmentService,
  Node as NodeService,
  Plant as PlantService,
} from '@/api/sdk.gen';
import NodeDiagram from '@/components/widgets/kinds/can-bus/parts/NodeDiagram.vue';
import { useDashboardLive } from '@/composables/useDashboardLive';
import { apiErrorMessage } from '@/util/apiError';
import {
  buildEnvironmentContents,
  type EnvironmentContents,
} from '@/util/environmentContents';

defineOptions({ name: 'NodeMap' });

const {
  nodes,
  environments,
  plants,
  crops,
  systemStatus,
  errors,
  refreshTopics,
} = useDashboardLive([
  'nodes',
  'environments',
  'plants',
  'crops',
  'system-status',
]);

const actionBusy = ref(false);
const actionError = ref<string | null>(null);
const dragging = ref(false);

const nodeList = computed(() => nodes.value ?? []);
const environmentList = computed(() => environments.value ?? []);
const plantList = computed(() => plants.value ?? []);
const serviceStatusError = computed(
  () => errors.value['system-status'] ?? null,
);
const environmentContents = computed(() =>
  buildEnvironmentContents(
    environmentList.value,
    crops.value ?? [],
    plantList.value,
  ),
);

// Live updates (node last-seen, status heartbeats) must not re-render the
// diagram while a node is being dragged, or the browser cancels the drag.
const displayNodes = shallowRef<NodePublic[]>([]);
const displayEnvironments = shallowRef<EnvironmentPublic[]>([]);
const displayPlants = shallowRef<PlantPublic[]>([]);
const displayContents = shallowRef<Map<number, EnvironmentContents>>(new Map());
const displayServiceStatus = shallowRef<SystemStatusPublic | null>(null);
const displayServiceStatusError = shallowRef<string | null>(null);

watchEffect(() => {
  if (dragging.value) return;
  displayNodes.value = nodeList.value;
  displayEnvironments.value = environmentList.value;
  displayPlants.value = plantList.value;
  displayContents.value = environmentContents.value;
  displayServiceStatus.value = systemStatus.value;
  displayServiceStatusError.value = serviceStatusError.value;
});

function nextSortOrder(items: { sort_order: number }[]): number {
  return items.reduce((max, item) => Math.max(max, item.sort_order), -1) + 1;
}

async function markNodeAssigned(node: NodePublic): Promise<void> {
  if (node.status !== 'discovered') return;
  const result = await NodeService.updateNode({
    path: { id: node.id },
    body: { status: 'assigned' },
  });
  if (result.error) throw result.error;
}

async function placePlant(node: NodePublic, environmentId: number): Promise<void> {
  actionBusy.value = true;
  actionError.value = null;
  try {
    const result = await PlantService.createPlant({
      body: {
        node_id: node.id,
        name: node.name || node.hardware_uid,
        species: '',
        environment_id: environmentId,
        crop_id: null,
        auto_watering: true,
        sort_order: nextSortOrder(plantList.value),
      },
    });
    if (result.error) throw result.error;
    await markNodeAssigned(node);
    refreshTopics(['environments', 'plants', 'crops', 'nodes']);
  } catch (err) {
    actionError.value = apiErrorMessage(err, 'Unable to place the plant node.');
  } finally {
    actionBusy.value = false;
  }
}

async function createEnvironment(node: NodePublic): Promise<void> {
  actionBusy.value = true;
  actionError.value = null;
  try {
    const result = await EnvironmentService.createEnvironment({
      body: {
        node_id: node.id,
        name: node.name || node.hardware_uid,
        descr: '',
        sort_order: nextSortOrder(environmentList.value),
      },
    });
    if (result.error) throw result.error;
    await markNodeAssigned(node);
    refreshTopics(['environments', 'plants', 'crops', 'nodes']);
  } catch (err) {
    actionError.value = apiErrorMessage(err, 'Unable to create the environment.');
  } finally {
    actionBusy.value = false;
  }
}
</script>

<template>
  <NodeDiagram
    :nodes="displayNodes"
    :environments="displayEnvironments"
    :plants="displayPlants"
    :environment-contents="displayContents"
    :service-status="displayServiceStatus"
    :service-status-error="displayServiceStatusError"
    :busy="actionBusy"
    :action-error="actionError"
    @place-plant="placePlant"
    @create-environment="createEnvironment"
    @dragging-change="dragging = $event"
  />
</template>
