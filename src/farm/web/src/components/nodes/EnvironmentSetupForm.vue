<script setup lang="ts">
import { ref } from 'vue';
import type { NodePublic } from '@/api/types.gen';
import { Environment as EnvironmentService, Node as NodeService } from '@/api/sdk.gen';
import { apiErrorMessage } from '@/util/apiError';

const props = defineProps<{
  node: NodePublic;
  sortOrder: number;
}>();

const emit = defineEmits<{
  saved: [];
  cancel: [];
}>();

const name = ref('');
const descr = ref('');
const busy = ref(false);
const actionError = ref<string | null>(null);

async function createEnvironmentForNode(): Promise<void> {
  const trimmedName = name.value.trim();
  if (!trimmedName) {
    actionError.value = 'Environment name is required.';
    return;
  }

  busy.value = true;
  actionError.value = null;
  try {
    const environmentResult = await EnvironmentService.createEnvironment({
      body: {
        node_id: props.node.id,
        name: trimmedName,
        descr: descr.value.trim(),
        sort_order: props.sortOrder,
      },
    });
    if (environmentResult.error) throw environmentResult.error;

    if (props.node.status === 'discovered') {
      const nodeResult = await NodeService.updateNode({
        path: { id: props.node.id },
        body: { status: 'assigned' },
      });
      if (nodeResult.error) throw nodeResult.error;
    }

    emit('saved');
  } catch (err) {
    actionError.value = apiErrorMessage(err, 'Unable to set up the environment.');
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <form
    class="space-y-3 rounded-md border border-gray-200 bg-gray-50 p-3 dark:border-gray-800 dark:bg-gray-800/40"
    @submit.prevent="createEnvironmentForNode"
  >
    <h3 class="text-sm font-semibold text-gray-900 dark:text-gray-100">
      Set up environment for {{ node.hardware_uid }}
    </h3>
    <p v-if="actionError" class="text-sm text-red-700 dark:text-red-300">{{ actionError }}</p>
    <div class="grid gap-3 sm:grid-cols-2">
      <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
        Environment name
        <input
          v-model="name"
          type="text"
          required
          placeholder="Propagation Shelf"
          class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
        />
      </label>
      <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
        Description
        <input
          v-model="descr"
          type="text"
          class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
        />
      </label>
    </div>
    <div class="flex items-center gap-2">
      <button
        type="submit"
        class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
        :disabled="busy"
      >
        {{ busy ? 'Saving…' : 'Create environment' }}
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
