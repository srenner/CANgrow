<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import type {
  CropPublic,
  EnvironmentPublic,
  NodePublic,
  PlantPublic,
} from '@/api/types.gen';
import {
  Crop as CropService,
  Environment as EnvironmentService,
  Node as NodeService,
  Plant as PlantService,
} from '@/api/sdk.gen';
import NodeAddForm from '@/components/nodes/NodeAddForm.vue';
import NodeCard from '@/components/nodes/NodeCard.vue';
import { apiErrorMessage } from '@/util/apiError';

const nodes = ref<NodePublic[]>([]);
const environments = ref<EnvironmentPublic[]>([]);
const plants = ref<PlantPublic[]>([]);
const crops = ref<CropPublic[]>([]);
const loading = ref(false);
const error = ref<string | null>(null);
const addOpen = ref(false);

const environmentByNodeId = computed(
  () =>
    new Map(
      environments.value
        .filter((environment) => environment.node_id != null)
        .map((environment) => [environment.node_id as number, environment]),
    ),
);

const plantByNodeId = computed(
  () =>
    new Map(
      plants.value
        .filter((plant) => plant.node_id != null)
        .map((plant) => [plant.node_id as number, plant]),
    ),
);

const environmentNames = computed(
  () => new Map(environments.value.map((environment) => [environment.id, environment.name])),
);

const cropNames = computed(
  () => new Map(crops.value.map((crop) => [crop.id, crop.name ?? `Crop ${crop.id}`])),
);

function linkedEnvironment(node: NodePublic): EnvironmentPublic | null {
  return environmentByNodeId.value.get(node.id) ?? null;
}

function linkedPlant(node: NodePublic): PlantPublic | null {
  return plantByNodeId.value.get(node.id) ?? null;
}

function plantLocation(plant: PlantPublic | null): string {
  if (plant == null) return 'Unplaced';
  if (plant.crop_id != null) {
    const cropName = cropNames.value.get(plant.crop_id);
    return cropName ? `Crop: ${cropName}` : 'In a crop';
  }
  if (plant.environment_id != null) {
    const environmentName = environmentNames.value.get(plant.environment_id);
    return environmentName ? `Environment: ${environmentName}` : 'In an environment';
  }
  return 'Unplaced';
}

async function loadAll(): Promise<void> {
  loading.value = true;
  error.value = null;
  try {
    const [nodeResult, environmentResult, plantResult, cropResult] = await Promise.all([
      NodeService.listNodes(),
      EnvironmentService.listEnvironments(),
      PlantService.listPlants(),
      CropService.listCrops(),
    ]);
    if (nodeResult.error) throw nodeResult.error;
    if (environmentResult.error) throw environmentResult.error;
    if (plantResult.error) throw plantResult.error;
    if (cropResult.error) throw cropResult.error;

    nodes.value = nodeResult.data ?? [];
    environments.value = environmentResult.data ?? [];
    plants.value = plantResult.data ?? [];
    crops.value = cropResult.data ?? [];
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to load nodes.');
  } finally {
    loading.value = false;
  }
}

async function onNodeCreated(): Promise<void> {
  addOpen.value = false;
  await loadAll();
}

onMounted(() => {
  void loadAll();
});
</script>

<template>
  <div class="mx-auto w-full max-w-5xl space-y-4 px-4 py-6">
    <div class="flex flex-wrap items-baseline justify-between gap-2">
      <h1><strong>NODES</strong></h1>
      <div class="flex items-center gap-2">
        <span
          v-if="!loading && !error && nodes.length"
          class="inline-flex items-center rounded-full bg-gray-100 px-2.5 py-0.5 text-xs font-medium tracking-wide text-gray-600 uppercase dark:bg-gray-800 dark:text-gray-300"
        >
          {{ nodes.length }} {{ nodes.length === 1 ? 'node' : 'nodes' }}
        </span>
        <button
          type="button"
          class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
          @click="addOpen = true"
        >
          Add node
        </button>
      </div>
    </div>

    <NodeAddForm v-if="addOpen" @created="onNodeCreated" @cancel="addOpen = false" />

    <p v-if="error" class="text-sm text-red-700 dark:text-red-300">{{ error }}</p>

    <p
      v-if="loading && !nodes.length"
      class="rounded-lg border border-gray-200 bg-white px-4 py-6 text-sm text-gray-500 shadow-sm dark:border-gray-800 dark:bg-gray-900 dark:text-gray-400"
    >
      Loading nodes…
    </p>
    <div
      v-else-if="!loading && !error && !nodes.length"
      class="rounded-lg border border-dashed border-gray-300 bg-white px-4 py-10 text-center shadow-sm dark:border-gray-700 dark:bg-gray-900"
    >
      <p class="text-sm font-medium text-gray-900 dark:text-gray-100">No nodes yet.</p>
      <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
        Add a node to start assigning it to an environment or plant.
      </p>
    </div>

    <div v-else class="space-y-3">
      <NodeCard
        v-for="node in nodes"
        :key="node.id"
        :node="node"
        :linked-plant="linkedPlant(node)"
        :linked-environment="linkedEnvironment(node)"
        :plant-location="plantLocation(linkedPlant(node))"
        :environments="environments"
        :plant-sort-order="plants.length"
        :environment-sort-order="environments.length + 1"
        @changed="loadAll"
      />
    </div>
  </div>
</template>

<style scoped></style>
