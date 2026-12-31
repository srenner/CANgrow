<script setup lang="ts">
import { ref } from 'vue';
import type { NodePublic } from '@/api/types.gen';
import { Node as NodeService } from '@/api/sdk.gen';
import { apiErrorMessage } from '@/util/apiError';
import {
  NODE_STATUSES,
  NODE_TYPES,
  normalizeNodeStatus,
  normalizeNodeType,
  nodeStatusMeta,
  nodeTypeLabel,
  parseNodeId,
  type NodeStatusValue,
  type NodeTypeValue,
} from '@/util/nodes';

interface EditNodeDraft {
  name: string;
  hardwareUid: string;
  nodeType: NodeTypeValue;
  nodeId: string;
  status: NodeStatusValue;
}

const props = defineProps<{
  node: NodePublic;
}>();

const emit = defineEmits<{
  saved: [];
  cancel: [];
}>();

const draft = ref<EditNodeDraft>({
  name: props.node.name ?? '',
  hardwareUid: props.node.hardware_uid,
  nodeType: normalizeNodeType(props.node.node_type),
  nodeId: props.node.node_id != null ? String(props.node.node_id) : '',
  status: normalizeNodeStatus(props.node.status),
});
const busy = ref(false);
const actionError = ref<string | null>(null);

async function saveNode(): Promise<void> {
  const hardwareUid = draft.value.hardwareUid.trim();
  if (!hardwareUid) {
    actionError.value = 'Hardware UID is required.';
    return;
  }
  const nodeId = parseNodeId(draft.value.nodeId);
  if (nodeId.error) {
    actionError.value = nodeId.error;
    return;
  }

  busy.value = true;
  actionError.value = null;
  try {
    const { error: requestError } = await NodeService.updateNode({
      path: { id: props.node.id },
      body: {
        hardware_uid: hardwareUid,
        name: draft.value.name.trim() || null,
        node_type: draft.value.nodeType,
        node_id: nodeId.value,
        status: draft.value.status,
      },
    });
    if (requestError) throw requestError;
    emit('saved');
  } catch (err) {
    actionError.value = apiErrorMessage(err, 'Unable to update the node.');
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <form
    class="space-y-3 rounded-md border border-gray-200 bg-gray-50 p-3 dark:border-gray-800 dark:bg-gray-800/40"
    @submit.prevent="saveNode"
  >
    <h3 class="text-sm font-semibold text-gray-900 dark:text-gray-100">Edit node</h3>
    <p v-if="actionError" class="text-sm text-red-700 dark:text-red-300">{{ actionError }}</p>
    <div class="grid gap-3 sm:grid-cols-2">
      <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
        Name
        <input
          v-model="draft.name"
          type="text"
          placeholder="e.g. Greenhouse A"
          class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
        />
      </label>
      <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
        Hardware UID
        <input
          v-model="draft.hardwareUid"
          type="text"
          required
          class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
        />
      </label>
      <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
        Node type
        <select
          v-model="draft.nodeType"
          class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
        >
          <option v-if="props.node.node_type === 'unknown'" value="unknown">
            {{ nodeTypeLabel('unknown') }}
          </option>
          <option v-for="type in NODE_TYPES" :key="type" :value="type">
            {{ nodeTypeLabel(type) }}
          </option>
        </select>
      </label>
      <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
        Node Id
        <input
          v-model="draft.nodeId"
          type="number"
          min="0"
          max="65535"
          step="1"
          class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
        />
      </label>
      <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
        Status
        <select
          v-model="draft.status"
          class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
        >
          <option v-for="status in NODE_STATUSES" :key="status" :value="status">
            {{ nodeStatusMeta(status).label }}
          </option>
        </select>
      </label>
    </div>
    <div class="flex items-center gap-2">
      <button
        type="submit"
        class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
        :disabled="busy"
      >
        {{ busy ? 'Saving…' : 'Save' }}
      </button>
      <button
        type="button"
        class="text-sm font-medium text-gray-600 hover:underline dark:text-gray-300"
        @click="emit('cancel')"
      >
        Cancel
      </button>
    </div>
  </form>
</template>

<style scoped></style>
