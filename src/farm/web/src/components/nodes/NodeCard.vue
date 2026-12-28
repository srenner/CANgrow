<script setup lang="ts">
import { computed, ref } from 'vue';
import { RouterLink } from 'vue-router';
import type { EnvironmentPublic, NodePublic, PlantPublic } from '@/api/types.gen';
import { Node as NodeService } from '@/api/sdk.gen';
import CanNodeIcon from '@/components/CanNodeIcon.vue';
import NodeTypeIcon from '@/components/NodeTypeIcon.vue';
import EnvironmentSetupForm from '@/components/nodes/EnvironmentSetupForm.vue';
import NodeEditForm from '@/components/nodes/NodeEditForm.vue';
import PlantSetupForm from '@/components/nodes/PlantSetupForm.vue';
import { apiErrorMessage } from '@/util/apiError';
import { formatDateTime } from '@/util/dates';
import { connectivityMeta, nodeConnectivity, nodeStatusMeta, nodeTypeLabel } from '@/util/nodes';

const props = defineProps<{
  node: NodePublic;
  linkedPlant: PlantPublic | null;
  linkedEnvironment: EnvironmentPublic | null;
  plantLocation: string;
  environments: EnvironmentPublic[];
  plantSortOrder: number;
  environmentSortOrder: number;
}>();

const emit = defineEmits<{
  changed: [];
}>();

const connectivity = computed(() =>
  connectivityMeta(nodeConnectivity(props.node.last_seen_at)),
);

const editing = ref(false);
const plantSetupOpen = ref(false);
const environmentSetupOpen = ref(false);
const confirmDelete = ref(false);
const busy = ref(false);
const actionError = ref<string | null>(null);

function closeForms(): void {
  editing.value = false;
  plantSetupOpen.value = false;
  environmentSetupOpen.value = false;
}

function startEdit(): void {
  closeForms();
  actionError.value = null;
  editing.value = true;
}

function startPlantSetup(): void {
  closeForms();
  actionError.value = null;
  plantSetupOpen.value = true;
}

function startEnvironmentSetup(): void {
  closeForms();
  actionError.value = null;
  environmentSetupOpen.value = true;
}

function onFormSaved(): void {
  closeForms();
  emit('changed');
}

async function deleteNode(): Promise<void> {
  busy.value = true;
  actionError.value = null;
  try {
    const { error: requestError } = await NodeService.deleteNode({ path: { id: props.node.id } });
    if (requestError) throw requestError;
    confirmDelete.value = false;
    emit('changed');
  } catch (err) {
    actionError.value = apiErrorMessage(err, 'Unable to delete the node.');
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <article
    class="space-y-3 rounded-lg border border-gray-200 bg-white p-4 shadow-sm dark:border-gray-800 dark:bg-gray-900"
  >
    <p
      v-if="actionError"
      class="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300"
    >
      {{ actionError }}
    </p>

    <div class="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
      <div class="flex min-w-0 items-start gap-3">
        <NodeTypeIcon :node-type="node.node_type" />
        <div class="min-w-0 space-y-1">
          <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
            <CanNodeIcon :status="node.status" :last-seen-at="node.last_seen_at" />
            <h2 class="text-lg font-semibold text-gray-900 dark:text-gray-100">
              {{ node.name || node.hardware_uid }}
            </h2>
            <span
              class="inline-flex items-center rounded-full bg-gray-100 px-2 py-0.5 text-xs font-medium text-gray-600 dark:bg-gray-800 dark:text-gray-300"
            >
              {{ nodeTypeLabel(node.node_type) }}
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
            <span>Node Id: {{ node.node_id ?? '—' }}</span>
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
          :to="`/plant/${linkedPlant.id}`"
          class="font-medium text-emerald-700 hover:underline dark:text-emerald-400"
        >
          Open plant
        </RouterLink>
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
      <RouterLink
        :to="`/environment/${linkedEnvironment.id}`"
        class="mt-1 inline-block text-xs font-medium text-emerald-700 hover:underline dark:text-emerald-400"
      >
        Open environment
      </RouterLink>
    </div>

    <div
      v-else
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
    <NodeEditForm
      v-if="editing"
      :node="node"
      @saved="onFormSaved"
      @cancel="editing = false"
    />
  </article>
</template>

<style scoped></style>
