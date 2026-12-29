<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import type { CropPublic, EnvironmentPublic, NodePublic, PlantPublic } from '@/api/types.gen'
import {
  Crop as CropService,
  Environment as EnvironmentService,
  Node as NodeService,
  Plant as PlantService,
} from '@/api/sdk.gen'
import CanBusStatus from '@/components/nodes/widgets/CanBusStatus.vue'
import CanBusWidget from '@/components/nodes/widgets/CanBusWidget.vue'
import CanTrafficStatus from '@/components/nodes/widgets/CanTrafficStatus.vue'
import CanTrafficWidget from '@/components/nodes/widgets/CanTrafficWidget.vue'
import FirmwareStatus from '@/components/nodes/widgets/FirmwareStatus.vue'
import FirmwareWidget from '@/components/nodes/widgets/FirmwareWidget.vue'
import NodeAddForm from '@/components/nodes/NodeAddForm.vue'
import NodeStatus from '@/components/nodes/widgets/NodeStatus.vue'
import NodeWidget from '@/components/nodes/widgets/NodeWidget.vue'
import NodesWidgetIcon from '@/components/nodes/widgets/NodesWidgetIcon.vue'
import {
  CAN_BUS_WIDGET,
  CAN_TRAFFIC_WIDGET,
  FIRMWARE_WIDGET,
  NODES_LAYOUT_STORAGE_KEY,
  nodeWidget,
  type NodesBoardWidget,
} from '@/components/nodes/widgets/registry'
import DataRateBadge from '@/components/widgets/DataRateBadge.vue'
import WidgetBoard from '@/components/widgets/WidgetBoard.vue'
import type { CanBusFrame } from '@/composables/useCanBusStream'
import { useDashboardLive, type DashboardTopic } from '@/composables/useDashboardLive'
import type { WidgetState } from '@/composables/useWidgetLayout'
import { apiErrorMessage } from '@/util/apiError'
import { canBusUnavailableMessage } from '@/util/canBus'

type StatefulWidget = { id: string; defaultState: WidgetState }

const widgetStates = ref<Record<string, WidgetState>>({})
const EMPTY_FRAMES: CanBusFrame[] = []

function stateOfWidget(widget: StatefulWidget): WidgetState {
  return widgetStates.value[widget.id] ?? widget.defaultState
}

function onWidgetStatesChange(states: Record<string, WidgetState>): void {
  widgetStates.value = states
}

const liveTopics = ref<DashboardTopic[]>(['system-status', 'nodes'])

const {
  nodes: liveNodes,
  canSummary,
  canNodeStats,
  canFrames,
  canFramesPaused,
  systemStatus,
  errors: liveErrors,
  toggleCanFramesPaused,
  clearCanFrames,
  refreshTopics,
} = useDashboardLive(liveTopics)

const loadedNodes = ref<NodePublic[]>([])
const environments = ref<EnvironmentPublic[]>([])
const plants = ref<PlantPublic[]>([])
const crops = ref<CropPublic[]>([])
const loading = ref(false)
const nodesReady = ref(false)
const error = ref<string | null>(null)
const addOpen = ref(false)

const nodes = computed(() => liveNodes.value ?? loadedNodes.value)

const pageError = computed(() => error.value ?? liveErrors.value['nodes'] ?? null)

const canUnavailable = computed(() =>
  canBusUnavailableMessage(systemStatus.value, liveErrors.value['system-status'] ?? null),
)
const canSummaryError = computed(() => liveErrors.value['can-summary'] ?? null)
const canStatsError = computed(() => liveErrors.value['can-node-stats'] ?? null)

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
  ...nodes.value.map((node) => nodeWidget(node, linkedPlant(node), linkedEnvironment(node))),
  CAN_BUS_WIDGET,
  CAN_TRAFFIC_WIDGET,
  FIRMWARE_WIDGET,
])

const desiredTopics = computed<DashboardTopic[]>(() => {
  const topics: DashboardTopic[] = ['system-status', 'nodes']
  if (canUnavailable.value !== null) return topics
  const nodeWidgets = widgets.value.filter((widget) => widget.kind === 'node')
  const busWidget = widgets.value.find((widget) => widget.kind === 'can-bus')
  const trafficWidget = widgets.value.find((widget) => widget.kind === 'can-traffic')
  if (nodeWidgets.some((widget) => stateOfWidget(widget) !== 'dismissed')) {
    topics.push('can-node-stats')
  }
  if (
    nodeWidgets.some((widget) => stateOfWidget(widget) === 'full') ||
    (trafficWidget !== undefined && stateOfWidget(trafficWidget) === 'full')
  ) {
    topics.push('can-frames')
  }
  if (
    (busWidget !== undefined && stateOfWidget(busWidget) !== 'dismissed') ||
    (trafficWidget !== undefined && stateOfWidget(trafficWidget) !== 'dismissed')
  ) {
    topics.push('can-summary')
  }
  return topics
})

watch(
  desiredTopics,
  (topics) => {
    liveTopics.value = topics
  },
  { immediate: true },
)

function framesForNodeWidget(widget: StatefulWidget): CanBusFrame[] {
  return stateOfWidget(widget) === 'full' ? canFrames.value : EMPTY_FRAMES
}

function trafficFrameCount(widget: StatefulWidget): number {
  if (stateOfWidget(widget) === 'full') return canFrames.value.length
  return canSummary.value?.buffered_frames ?? 0
}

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
          class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
          @click="addOpen = true"
        >
          Add node
        </button>
      </div>
    </div>

    <NodeAddForm v-if="addOpen" @created="onNodeCreated" @cancel="addOpen = false" />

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
      @states-change="onWidgetStatesChange"
    >
      <template #icon="{ widget }">
        <NodesWidgetIcon :kind="widget.kind" />
      </template>

      <template #status="{ widget }">
        <NodeStatus
          v-if="widget.kind === 'node'"
          :node="widget.node"
          :stats="canNodeStats.get(widget.node.id) ?? null"
          :stats-error="canStatsError"
          :can-unavailable="canUnavailable"
        />
        <CanBusStatus
          v-else-if="widget.kind === 'can-bus'"
          :summary="canSummary"
          :unavailable-message="canUnavailable"
          :summary-error="canSummaryError"
        />
        <CanTrafficStatus
          v-else-if="widget.kind === 'can-traffic'"
          :frame-count="trafficFrameCount(widget)"
          :paused="canFramesPaused"
          :unavailable-message="canUnavailable"
        />
        <FirmwareStatus v-else :nodes="nodes" />
      </template>

      <template #default="{ widget }">
        <NodeWidget
          v-if="widget.kind === 'node'"
          :node="widget.node"
          :linked-plant="linkedPlant(widget.node)"
          :linked-environment="linkedEnvironment(widget.node)"
          :plant-location="plantLocation(linkedPlant(widget.node))"
          :environments="environments"
          :plant-sort-order="plants.length"
          :environment-sort-order="environments.length + 1"
          :frames="framesForNodeWidget(widget)"
          :stats="canNodeStats.get(widget.node.id) ?? null"
          :stats-error="canStatsError"
          :can-unavailable="canUnavailable"
          @changed="onNodeChanged"
        />
        <CanBusWidget
          v-else-if="widget.kind === 'can-bus'"
          :summary="canSummary"
          :system-status="systemStatus"
          :unavailable-message="canUnavailable"
          :summary-error="canSummaryError"
        />
        <CanTrafficWidget
          v-else-if="widget.kind === 'can-traffic'"
          :frames="canFrames"
          :nodes="nodes"
          :paused="canFramesPaused"
          :unavailable-message="canUnavailable"
          @toggle-pause="toggleCanFramesPaused"
          @clear="clearCanFrames"
        />
        <FirmwareWidget v-else :nodes="nodes" />
      </template>
    </WidgetBoard>
  </div>
</template>

<style scoped></style>
