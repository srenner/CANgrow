<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { CropPublic, EnvironmentPublic, NodePublic, PlantPublic } from '@/api/types.gen'
import {
  Crop as CropService,
  Environment as EnvironmentService,
  Node as NodeService,
  Plant as PlantService,
} from '@/api/sdk.gen'
import FirmwareBuildForm from '@/components/nodes/FirmwareBuildForm.vue'
import FirmwareReleasesPanel from '@/components/nodes/FirmwareReleasesPanel.vue'
import NodeAddForm from '@/components/nodes/NodeAddForm.vue'
import {
  CAN_BUS_WIDGET,
  FIRMWARE_WIDGET,
  NODES_LAYOUT_STORAGE_KEY,
  nodeWidget,
  type NodesBoardWidget,
} from '@/components/widgets/registries/nodes'
import DataRateBadge from '@/components/widgets/DataRateBadge.vue'
import WidgetBoard from '@/components/widgets/WidgetBoard.vue'
import { useDashboardLive } from '@/composables/useDashboardLive'
import { apiErrorMessage } from '@/util/apiError'

const {
  nodes: liveNodes,
  errors: liveErrors,
  refreshTopics,
} = useDashboardLive(['nodes'])

const loadedNodes = ref<NodePublic[]>([])
const environments = ref<EnvironmentPublic[]>([])
const plants = ref<PlantPublic[]>([])
const crops = ref<CropPublic[]>([])
const loading = ref(false)
const nodesReady = ref(false)
const error = ref<string | null>(null)
const addOpen = ref(false)
const buildOpen = ref(false)

const nodes = computed(() => liveNodes.value ?? loadedNodes.value)

const pageError = computed(() => error.value ?? liveErrors.value['nodes'] ?? null)

const boardReady = computed(() => liveNodes.value !== null || nodesReady.value)

const environmentByNodeId = computed(
  () =>
    new Map(
      environments.value
        .filter((environment) => environment.node_id != null)
        .map((environment) => [environment.node_id as number, environment]),
    ),
)

const plantByNodeId = computed(
  () =>
    new Map(
      plants.value
        .filter((plant) => plant.node_id != null)
        .map((plant) => [plant.node_id as number, plant]),
    ),
)

const environmentNames = computed(
  () => new Map(environments.value.map((environment) => [environment.id, environment.name])),
)

const cropNames = computed(
  () => new Map(crops.value.map((crop) => [crop.id, crop.name ?? `Crop ${crop.id}`])),
)

const widgets = computed<NodesBoardWidget[]>(() => [
  ...nodes.value.map((node) => {
    const plant = linkedPlant(node)
    return nodeWidget(node, plant, linkedEnvironment(node), {
      plantLocation: plantLocation(plant),
      environments: environments.value,
      plantSortOrder: plants.value.length,
      environmentSortOrder: environments.value.length + 1,
    })
  }),
  CAN_BUS_WIDGET,
  FIRMWARE_WIDGET,
])

function linkedEnvironment(node: NodePublic): EnvironmentPublic | null {
  return environmentByNodeId.value.get(node.id) ?? null
}

function linkedPlant(node: NodePublic): PlantPublic | null {
  return plantByNodeId.value.get(node.id) ?? null
}

function plantLocation(plant: PlantPublic | null): string {
  if (plant == null) return 'Unplaced'
  if (plant.crop_id != null) {
    const cropName = cropNames.value.get(plant.crop_id)
    return cropName ? `Crop: ${cropName}` : 'In a crop'
  }
  if (plant.environment_id != null) {
    const environmentName = environmentNames.value.get(plant.environment_id)
    return environmentName ? `Environment: ${environmentName}` : 'In an environment'
  }
  return 'Unplaced'
}

async function loadAll(): Promise<void> {
  loading.value = true
  error.value = null
  try {
    const [nodeResult, environmentResult, plantResult, cropResult] = await Promise.all([
      NodeService.listNodes(),
      EnvironmentService.listEnvironments(),
      PlantService.listPlants(),
      CropService.listCrops(),
    ])
    if (nodeResult.error) throw nodeResult.error
    if (environmentResult.error) throw environmentResult.error
    if (plantResult.error) throw plantResult.error
    if (cropResult.error) throw cropResult.error

    loadedNodes.value = nodeResult.data ?? []
    environments.value = environmentResult.data ?? []
    plants.value = plantResult.data ?? []
    crops.value = cropResult.data ?? []
    nodesReady.value = true
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to load nodes.')
  } finally {
    loading.value = false
  }
}

async function onNodeCreated(): Promise<void> {
  addOpen.value = false
  await loadAll()
  refreshTopics(['nodes'])
}

async function onNodeChanged(): Promise<void> {
  await loadAll()
  refreshTopics(['nodes'])
}

onMounted(() => {
  void loadAll()
})
</script>

<template>
  <div class="mx-auto w-full max-w-5xl space-y-4 px-4 py-6">
    <div class="flex flex-wrap items-baseline justify-between gap-2">
      <h1><strong>NODES</strong></h1>
      <div class="flex items-center gap-2">
        <DataRateBadge />
        <span
          v-if="!loading && !pageError && nodes.length"
          class="inline-flex items-center rounded-full bg-gray-100 px-2.5 py-0.5 text-xs font-medium tracking-wide text-gray-600 uppercase dark:bg-gray-800 dark:text-gray-300"
        >
          {{ nodes.length }} {{ nodes.length === 1 ? 'node' : 'nodes' }}
        </span>
        <button
          type="button"
          class="rounded-md border border-emerald-600 px-3 py-1.5 text-sm font-medium text-emerald-700 hover:bg-emerald-50 disabled:opacity-60 dark:text-emerald-300 dark:hover:bg-emerald-950/30"
          @click="buildOpen = !buildOpen"
        >
          Build node firmware
        </button>
        <button
          type="button"
          class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
          @click="addOpen = true"
        >
          Add node
        </button>
      </div>
    </div>

    <FirmwareBuildForm v-if="buildOpen" @close="buildOpen = false" />

    <NodeAddForm v-if="addOpen" @created="onNodeCreated" @cancel="addOpen = false" />

    <FirmwareReleasesPanel />

    <p v-if="pageError" class="text-sm text-red-700 dark:text-red-300">{{ pageError }}</p>

    <p
      v-if="!nodesReady && liveNodes === null && loading"
      class="rounded-lg border border-gray-200 bg-white px-4 py-6 text-sm text-gray-500 shadow-sm dark:border-gray-800 dark:bg-gray-900 dark:text-gray-400"
    >
      Loading nodes…
    </p>
    <div
      v-if="!loading && !pageError && !nodes.length"
      class="rounded-lg border border-dashed border-gray-300 bg-white px-4 py-6 text-center shadow-sm dark:border-gray-700 dark:bg-gray-900"
    >
      <p class="text-sm font-medium text-gray-900 dark:text-gray-100">No nodes yet.</p>
      <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
        Add a node to start assigning it to an environment or plant.
      </p>
    </div>

    <WidgetBoard
      v-if="boardReady"
      :widgets="widgets"
      :scope-key="NODES_LAYOUT_STORAGE_KEY"
      :reconcile-ready="boardReady"
      @changed="onNodeChanged"
    />
  </div>
</template>

<style scoped></style>
