<script setup lang="ts">
import { ref } from 'vue';
import { Node as NodeService } from '@/api/sdk.gen';
import { apiErrorMessage } from '@/util/apiError';
import {
  NODE_STATUSES,
  NODE_TYPES,
  nodeStatusMeta,
  nodeTypeLabel,
  parseCanNodeId,
  type NodeStatusValue,
  type NodeTypeValue,
} from '@/util/nodes';

interface AddNodeDraft {
  name: string;
  hardwareUid: string;
  nodeType: NodeTypeValue;
  canNodeId: string;
  status: NodeStatusValue;
}

const emit = defineEmits<{
  created: [];
  cancel: [];
}>();

const draft = ref<AddNodeDraft>({
  name: '',
  hardwareUid: '',
  nodeType: 'plant',
  canNodeId: '',
  status: 'discovered',
});
const busy = ref(false);
const actionError = ref<string | null>(null);

async function createNode(): Promise<void> {
  const hardwareUid = draft.value.hardwareUid.trim();
  if (!hardwareUid) {
    actionError.value = 'Hardware UID is required.';
    return;
  }
  const canNodeId = parseCanNodeId(draft.value.canNodeId);
  if (canNodeId.error) {
    actionError.value = canNodeId.error;
    return;
  }

  busy.value = true;
  actionError.value = null;
  try {
    const { error: requestError } = await NodeService.createNode({
      body: {
        hardware_uid: hardwareUid,
        name: draft.value.name.trim() || null,
        node_type: draft.value.nodeType,
        can_node_id: canNodeId.value,
        status: draft.value.status,
      },
    });
    if (requestError) throw requestError;
    emit('created');
  } catch (err) {
    actionError.value = apiErrorMessage(err, 'Unable to create the node.');
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <form
    class="space-y-3 rounded-lg border border-gray-200 bg-white p-4 shadow-sm dark:border-gray-800 dark:bg-gray-900"
    @submit.prevent="createNode"
  >
    <h2 class="text-base font-semibold text-gray-900 dark:text-gray-100">Add node</h2>
    <p
      v-if="actionError"
      class="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300"
    >
      {{ actionError }}
    </p>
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
          placeholder="cangrow-plant-0002"
          class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
        />
      </label>
      <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
        Node type
        <select
          v-model="draft.nodeType"
          class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
        >
          <option v-for="type in NODE_TYPES" :key="type" :value="type">
            {{ nodeTypeLabel(type) }}
          </option>
        </select>
      </label>
      <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
        CAN node ID
        <input
          v-model="draft.canNodeId"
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
        {{ busy ? 'Saving…' : 'Create node' }}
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
