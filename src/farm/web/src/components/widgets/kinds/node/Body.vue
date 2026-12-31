<script setup lang="ts">
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { ChevronDownIcon, ChevronUpIcon } from '@heroicons/vue/24/outline'
import type { EnvironmentPublic, NodePublic, PlantPublic } from '@/api/types.gen'
import { Node as NodeService } from '@/api/sdk.gen'
import CanNodeIcon from '@/components/CanNodeIcon.vue'
import CanFrameTerminal from '@/components/can/CanFrameTerminal.vue'
import NodeTypeIcon from '@/components/NodeTypeIcon.vue'
import EnvironmentSetupForm from '@/components/nodes/EnvironmentSetupForm.vue'
import NodeConfigWizard from '@/components/nodes/NodeConfigWizard.vue'
import NodeEditForm from '@/components/nodes/NodeEditForm.vue'
import PlantSetupForm from '@/components/nodes/PlantSetupForm.vue'
import {
  useDashboardLive,
  type DashboardTopic,
} from '@/composables/useDashboardLive'
import { apiErrorMessage } from '@/util/apiError'
import { canBusUnavailableMessage } from '@/util/canBus'
import { firmwareVersionLabel, formatAge, protocolVersionLabel } from '@/util/canTelemetry'
import { formatDateTime } from '@/util/dates'
import { downloadBase64File } from '@/util/firmwareDownload'
import { connectivityMeta, nodeConnectivity, nodeStatusMeta, nodeTypeLabel } from '@/util/nodes'

defineOptions({ name: 'NodeBody' })

const props = defineProps<{
  node: NodePublic | null
  missingNodeMessage?: string
  linkedPlant?: PlantPublic | null
  linkedEnvironment?: EnvironmentPublic | null
  plantLocation?: string
  environments?: EnvironmentPublic[]
  plantSortOrder?: number
  environmentSortOrder?: number
}>()

const emit = defineEmits<{
  changed: []
}>()

const topics = computed<DashboardTopic[]>(() => {
  if (props.node == null) return []
  const list: DashboardTopic[] = [
    'nodes',
    'can-node-stats',
    'system-status',
    'can-frames',
  ]
  if (
    props.environments === undefined ||
    props.linkedPlant === undefined ||
    props.linkedEnvironment === undefined ||
    props.plantLocation === undefined
  ) {
    list.push('environments', 'plants', 'crops')
  }
  return list
})

const {
  environments: liveEnvironments,
  nodes: liveNodes,
  plants,
  crops,
  canFrames,
  canNodeStats,
  errors,
  systemStatus,
} = useDashboardLive(topics)

const node = computed(
  () =>
    (liveNodes.value?.find((item) => item.id === props.node?.id) ??
      props.node) as NodePublic,
)
const environments = computed(
  () => props.environments ?? liveEnvironments.value ?? [],
)
const plantList = computed(() => plants.value ?? [])
const linkedPlant = computed<PlantPublic | null>(() => {
  if (props.linkedPlant !== undefined) return props.linkedPlant
  if (props.node == null) return null
  return (
    plantList.value.find((plant) => plant.node_id === props.node?.id) ?? null
  )
})
const linkedEnvironment = computed<EnvironmentPublic | null>(() => {
  if (props.linkedEnvironment !== undefined) return props.linkedEnvironment
  if (props.node == null) return null
  return (
    environments.value.find((environment) => environment.node_id === props.node?.id) ??
    null
  )
})
const plantLocation = computed(() => {
  if (props.plantLocation !== undefined) return props.plantLocation
  const plant = linkedPlant.value
  if (!plant) return 'Unplaced'
  if (plant.crop_id != null) {
    const crop = (crops.value ?? []).find((item) => item.id === plant.crop_id)
    return crop?.name ? `Crop: ${crop.name}` : 'In a crop'
  }
  if (plant.environment_id != null) {
    const environment = environments.value.find((item) => item.id === plant.environment_id)
    return environment?.name ? `Environment: ${environment.name}` : 'In an environment'
  }
  return 'Unplaced'
})
const plantSortOrder = computed(() => props.plantSortOrder ?? plantList.value.length)
const environmentSortOrder = computed(
  () => props.environmentSortOrder ?? environments.value.length + 1,
)
const frames = computed(() => canFrames.value)
const stats = computed(() =>
  props.node != null ? (canNodeStats.value.get(props.node.id) ?? null) : null,
)
const statsError = computed(() => errors.value['can-node-stats'] ?? null)
const canUnavailable = computed(() =>
  canBusUnavailableMessage(
    systemStatus.value,
    errors.value['system-status'] ?? null,
  ),
)

const connectivity = computed(() => connectivityMeta(nodeConnectivity(node.value.last_seen_at)))

const nodeFrames = computed(() =>
  frames.value.filter((frame) => frame.node_record_id === node.value.id),
)
const latestNodeFrame = computed(() => nodeFrames.value.slice(-1))

const recentCanExpanded = ref(false)
const editing = ref(false)
const plantSetupOpen = ref(false)
const environmentSetupOpen = ref(false)
const configOpen = ref(false)
const confirmDelete = ref(false)
const busy = ref(false)
const actionError = ref<string | null>(null)
const actionMessage = ref<string | null>(null)

const isStarter = computed(() => node.value.is_starter)
const controlsDisabled = computed(
  () => isStarter.value || node.value.node_type === 'unknown',
)

function closeForms(): void {
  editing.value = false
  plantSetupOpen.value = false
  environmentSetupOpen.value = false
  configOpen.value = false
}

function startEdit(): void {
  closeForms()
  actionError.value = null
  editing.value = true
}

function startPlantSetup(): void {
  closeForms()
  actionError.value = null
  plantSetupOpen.value = true
}

function startEnvironmentSetup(): void {
  closeForms()
  actionError.value = null
  environmentSetupOpen.value = true
}

function startConfig(): void {
  closeForms()
  actionError.value = null
  actionMessage.value = null
  configOpen.value = true
}

function onFormSaved(): void {
  closeForms()
  emit('changed')
}

async function identifyNode(): Promise<void> {
  busy.value = true
  actionError.value = null
  actionMessage.value = null
  try {
    const { error: requestError } = await NodeService.identifyNode({
      path: { id: node.value.id },
    })
    if (requestError) throw requestError
    actionMessage.value = 'Identify blink sent to the node.'
  } catch (err) {
    actionError.value = apiErrorMessage(err, 'Unable to send the identify command.')
  } finally {
    busy.value = false
  }
}

async function downloadInstaller(): Promise<void> {
  busy.value = true
  actionError.value = null
  actionMessage.value = null
  try {
    const {
      data,
      error: requestError,
    } = await NodeService.generateNodeInstaller({ path: { id: node.value.id } })
    if (requestError) throw requestError
    if (!data) throw new Error('Installer response was empty.')
    downloadBase64File(data.filename, data.content_base64)
  } catch (err) {
    actionError.value = apiErrorMessage(err, 'Unable to build the installer.')
  } finally {
    busy.value = false
  }
}

async function deleteNode(): Promise<void> {
  busy.value = true
  actionError.value = null
  try {
    const { error: requestError } = await NodeService.deleteNode({ path: { id: node.value.id } })
    if (requestError) throw requestError
    confirmDelete.value = false
    emit('changed')
  } catch (err) {
    actionError.value = apiErrorMessage(err, 'Unable to delete the node.')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="space-y-3 pt-3">
    <p
      v-if="!node"
      class="text-sm text-gray-500 dark:text-gray-400"
    >
      {{ missingNodeMessage ?? 'No node linked.' }}
    </p>
    <template v-else>
    <p
      v-if="actionError"
      class="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300"
    >
      {{ actionError }}
    </p>
    <p
      v-if="actionMessage"
      class="rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-700 dark:border-emerald-900/60 dark:bg-emerald-950/40 dark:text-emerald-300"
    >
      {{ actionMessage }}
    </p>

    <div class="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
      <div class="flex min-w-0 items-start gap-3">
        <NodeTypeIcon :node-type="node.node_type" />
        <div class="min-w-0 space-y-1">
          <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
            <CanNodeIcon :status="node.status" :last-seen-at="node.last_seen_at" />
            <h4 class="text-base font-semibold text-gray-900 dark:text-gray-100">
              {{ node.name || node.hardware_uid }}
            </h4>
            <span
              class="inline-flex items-center rounded-full bg-gray-100 px-2 py-0.5 text-xs font-medium text-gray-600 dark:bg-gray-800 dark:text-gray-300"
            >
              {{ nodeTypeLabel(node.node_type) }}
            </span>
            <span
              v-if="isStarter"
              class="inline-flex items-center rounded-full bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-800 dark:bg-amber-950/40 dark:text-amber-300"
            >
              Starter · Unconfigured
            </span>
            <span
              class="inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium"
              :class="nodeStatusMeta(node.status).badgeClass"
            >
              {{ nodeStatusMeta(node.status).label }}
            </span>
            <span
              class="inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium"
              :class="connectivity.badgeClass"
            >
              {{ connectivity.label }}
            </span>
          </div>
          <p class="text-xs text-gray-500 dark:text-gray-400">
            <span v-if="node.name">UID: {{ node.hardware_uid }}</span>
            <span v-if="node.name">·</span>
            <span>CAN node {{ node.node_id ?? '—' }}</span>
            <span>
              · Last seen:
              {{ node.last_seen_at != null ? formatDateTime(node.last_seen_at) : 'Never' }}
            </span>
          </p>
        </div>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <button
          type="button"
          class="rounded-md border border-gray-300 px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-60 dark:border-gray-700 dark:text-gray-200 dark:hover:bg-gray-800"
          :disabled="busy || node.node_id == null"
          @click="identifyNode"
        >
          Identify
        </button>
        <button
          type="button"
          class="rounded-md border border-gray-300 px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-60 dark:border-gray-700 dark:text-gray-200 dark:hover:bg-gray-800"
          :disabled="busy"
          @click="startEdit"
        >
          Edit
        </button>
        <template v-if="confirmDelete">
          <span class="text-xs text-gray-500 dark:text-gray-400">Delete node?</span>
          <button
            type="button"
            class="rounded bg-red-600 px-2 py-1 text-xs font-medium text-white hover:bg-red-700 disabled:opacity-60"
            :disabled="busy"
            @click="deleteNode"
          >
            Confirm
          </button>
          <button
            type="button"
            class="text-xs font-medium text-gray-600 hover:underline dark:text-gray-300"
            @click="confirmDelete = false"
          >
            Cancel
          </button>
        </template>
        <button
          v-else
          type="button"
          class="rounded-md border border-red-200 px-3 py-1.5 text-sm font-medium text-red-700 hover:bg-red-50 disabled:opacity-60 dark:border-red-900/60 dark:text-red-300 dark:hover:bg-red-950/30"
          :disabled="busy"
          @click="confirmDelete = true"
        >
          Delete
        </button>
      </div>
    </div>

    <div
      v-if="isStarter"
      class="space-y-2 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm dark:border-amber-900/60 dark:bg-amber-950/30"
    >
      <p class="text-amber-900 dark:text-amber-200">
        This node is running starter firmware. Hardware controls are disabled until
        a farm-generated installer is flashed and the real firmware reports in.
      </p>
      <div class="flex flex-wrap items-center gap-2">
        <button
          type="button"
          class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
          :disabled="busy"
          @click="startConfig"
        >
          Configure node
        </button>
        <button
          v-if="node.config != null"
          type="button"
          class="rounded-md border border-gray-300 px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-white disabled:opacity-60 dark:border-gray-700 dark:text-gray-200 dark:hover:bg-gray-800"
          :disabled="busy"
          @click="downloadInstaller"
        >
          Download installer
        </button>
      </div>
    </div>

    <div
      v-if="linkedPlant"
      class="rounded-md border border-gray-200 bg-gray-50 px-3 py-2 text-sm dark:border-gray-800 dark:bg-gray-800/60"
    >
      <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
        <span class="font-medium text-gray-900 dark:text-gray-100">
          {{ linkedPlant.name }}
        </span>
        <span class="text-gray-500 dark:text-gray-400">
          {{ linkedPlant.species }}
        </span>
        <span class="text-xs text-gray-500 dark:text-gray-400">
          {{ plantLocation }}
        </span>
      </div>
      <p class="mt-1 flex flex-wrap gap-x-3 text-xs text-gray-500 dark:text-gray-400">
        <RouterLink
          v-if="linkedPlant.crop_id != null"
          :to="`/crop/${linkedPlant.crop_id}`"
          class="font-medium text-emerald-700 hover:underline dark:text-emerald-400"
        >
          Open crop
        </RouterLink>
        <RouterLink
          v-else-if="linkedPlant.environment_id != null"
          :to="`/environment/${linkedPlant.environment_id}`"
          class="font-medium text-emerald-700 hover:underline dark:text-emerald-400"
        >
          Open environment
        </RouterLink>
        <span v-else>Assign this plant to a crop or environment from the Crops page.</span>
      </p>
    </div>

    <div
      v-else-if="linkedEnvironment"
      class="rounded-md border border-gray-200 bg-gray-50 px-3 py-2 text-sm dark:border-gray-800 dark:bg-gray-800/60"
    >
      <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
        <span class="font-medium text-gray-900 dark:text-gray-100">
          {{ linkedEnvironment.name }}
        </span>
        <span v-if="linkedEnvironment.descr" class="text-gray-500 dark:text-gray-400">
          {{ linkedEnvironment.descr }}
        </span>
      </div>
    </div>

    <div
      v-else-if="!controlsDisabled"
      class="flex flex-wrap items-center justify-between gap-2 rounded-md border border-dashed border-gray-300 px-3 py-2 dark:border-gray-700"
    >
      <p class="text-sm text-gray-500 dark:text-gray-400">
        {{
          node.node_type === 'plant'
            ? 'No plant linked to this node yet.'
            : 'No environment linked to this node yet.'
        }}
      </p>
      <button
        v-if="node.node_type === 'plant'"
        type="button"
        class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
        :disabled="busy"
        @click="startPlantSetup"
      >
        Set up plant
      </button>
      <button
        v-else-if="node.node_type === 'environment'"
        type="button"
        class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
        :disabled="busy"
        @click="startEnvironmentSetup"
      >
        Set up environment
      </button>
    </div>

    <div class="grid gap-3 lg:grid-cols-2">
      <section class="rounded-md border border-gray-200 p-3 dark:border-gray-800">
        <h5 class="text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
          Firmware
        </h5>
        <dl class="mt-2 grid grid-cols-2 gap-x-4 gap-y-1 text-sm">
          <dt class="text-gray-500 dark:text-gray-400">Firmware</dt>
          <dd class="text-right font-medium text-gray-900 dark:text-gray-100">
            {{ firmwareVersionLabel(node) }}
          </dd>
          <dt class="text-gray-500 dark:text-gray-400">Protocol</dt>
          <dd class="text-right text-gray-700 dark:text-gray-300">
            {{ protocolVersionLabel(node) }}
          </dd>
          <dt class="text-gray-500 dark:text-gray-400">Board</dt>
          <dd class="text-right text-gray-700 dark:text-gray-300">
            {{ node.board_id ?? 'Not reported' }}
          </dd>
          <dt class="text-gray-500 dark:text-gray-400">Reported</dt>
          <dd class="text-right text-gray-700 dark:text-gray-300">
            {{
              node.firmware_reported_at != null
                ? formatDateTime(node.firmware_reported_at)
                : 'Never'
            }}
          </dd>
        </dl>
        <p
          v-if="node.build_seq == null"
          class="mt-2 text-xs text-gray-500 dark:text-gray-400"
        >
          A node reports firmware in a VERSION frame.
        </p>
      </section>

      <section class="rounded-md border border-gray-200 p-3 dark:border-gray-800">
        <div class="flex items-center justify-between gap-2">
          <h5
            class="text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400"
          >
            CAN statistics
          </h5>
          <span v-if="stats" class="text-[11px] text-gray-500 dark:text-gray-400">
            {{ stats.stale ? 'Stale snapshot' : 'Since service start' }}
          </span>
        </div>
        <p v-if="canUnavailable" class="mt-2 text-sm text-gray-500 dark:text-gray-400">
          {{ canUnavailable }}
        </p>
        <p v-else-if="statsError" class="mt-2 text-sm text-amber-700 dark:text-amber-400">
          {{ statsError }}
        </p>
        <p v-else-if="!stats" class="mt-2 text-sm text-gray-500 dark:text-gray-400">
          No CAN traffic recorded for this node.
        </p>
        <dl v-else class="mt-2 grid grid-cols-2 gap-2 text-sm">
          <div class="rounded bg-gray-50 px-2.5 py-2 dark:bg-gray-800/60">
            <dt class="text-xs text-gray-500 dark:text-gray-400">Received</dt>
            <dd class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
              {{ stats.rx_frames }}
            </dd>
          </div>
          <div class="rounded bg-gray-50 px-2.5 py-2 dark:bg-gray-800/60">
            <dt class="text-xs text-gray-500 dark:text-gray-400">Transmitted</dt>
            <dd class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
              {{ stats.tx_frames }}
            </dd>
          </div>
          <div class="rounded bg-gray-50 px-2.5 py-2 dark:bg-gray-800/60">
            <dt class="text-xs text-gray-500 dark:text-gray-400">Rate</dt>
            <dd class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
              {{ stats.frames_per_second.toFixed(1) }} fps
            </dd>
          </div>
          <div class="rounded bg-gray-50 px-2.5 py-2 dark:bg-gray-800/60">
            <dt class="text-xs text-gray-500 dark:text-gray-400">Last frame</dt>
            <dd class="font-semibold text-gray-900 dark:text-gray-100">
              {{ formatAge(stats.last_frame_age_ms) }}
            </dd>
          </div>
        </dl>
      </section>
    </div>

    <section>
      <div class="mb-2 flex items-center justify-between gap-2">
        <h5 class="text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
          Recent CAN data
        </h5>
        <button
          v-if="!canUnavailable && nodeFrames.length"
          type="button"
          class="inline-flex items-center gap-1 text-xs font-medium text-gray-600 hover:text-gray-900 dark:text-gray-300 dark:hover:text-gray-100"
          :aria-expanded="recentCanExpanded"
          @click="recentCanExpanded = !recentCanExpanded"
        >
          <ChevronUpIcon v-if="recentCanExpanded" class="size-3.5" aria-hidden="true" />
          <ChevronDownIcon v-else class="size-3.5" aria-hidden="true" />
          {{ recentCanExpanded ? 'Collapse' : 'Expand' }}
        </button>
      </div>
      <p v-if="canUnavailable" class="text-sm text-gray-500 dark:text-gray-400">
        {{ canUnavailable }}
      </p>
      <CanFrameTerminal
        v-else
        :frames="recentCanExpanded ? nodeFrames : latestNodeFrame"
        :nodes="[node]"
        :compact="!recentCanExpanded"
        aria-label="Recent CAN data"
        empty-text="No CAN frames attributed to this node yet."
      />
    </section>

    <PlantSetupForm
      v-if="plantSetupOpen"
      :node="node"
      :environments="environments"
      :sort-order="plantSortOrder"
      @saved="onFormSaved"
      @cancel="plantSetupOpen = false"
    />
    <EnvironmentSetupForm
      v-if="environmentSetupOpen"
      :node="node"
      :sort-order="environmentSortOrder"
      @saved="onFormSaved"
      @cancel="environmentSetupOpen = false"
    />
    <NodeEditForm v-if="editing" :node="node" @saved="onFormSaved" @cancel="editing = false" />
    <NodeConfigWizard
      v-if="configOpen && isStarter"
      :node="node"
      @saved="onFormSaved"
      @cancel="configOpen = false"
    />
    </template>
  </div>
</template>
