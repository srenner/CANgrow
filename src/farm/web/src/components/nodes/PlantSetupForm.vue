<script setup lang="ts">
import { ref } from 'vue';
import type { EnvironmentPublic, NodePublic } from '@/api/types.gen';
import { Node as NodeService, Plant as PlantService } from '@/api/sdk.gen';
import { apiErrorMessage } from '@/util/apiError';

const props = defineProps<{
  node: NodePublic;
  environments: EnvironmentPublic[];
  sortOrder: number;
}>();

const emit = defineEmits<{
  saved: [];
  cancel: [];
}>();

const name = ref('');
const species = ref('');
const environmentId = ref<number | null>(null);
const autoWatering = ref(true);
const busy = ref(false);
const actionError = ref<string | null>(null);

async function createPlantForNode(): Promise<void> {
  const trimmedName = name.value.trim();
  const trimmedSpecies = species.value.trim();
  if (!trimmedName) {
    actionError.value = 'Plant name is required.';
    return;
  }
  if (!trimmedSpecies) {
    actionError.value = 'Plant species is required.';
    return;
  }

  busy.value = true;
  actionError.value = null;
  try {
    const plantResult = await PlantService.createPlant({
      body: {
        node_id: props.node.id,
        name: trimmedName,
        species: trimmedSpecies,
        environment_id: environmentId.value,
        crop_id: null,
        auto_watering: autoWatering.value,
        sort_order: props.sortOrder,
      },
    });
    if (plantResult.error) throw plantResult.error;

    if (props.node.status === 'discovered') {
      const nodeResult = await NodeService.updateNode({
        path: { id: props.node.id },
        body: { status: 'assigned' },
      });
      if (nodeResult.error) throw nodeResult.error;
    }

    emit('saved');
  } catch (err) {
    actionError.value = apiErrorMessage(err, 'Unable to set up the plant.');
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <form
    class="space-y-3 rounded-md border border-gray-200 bg-gray-50 p-3 dark:border-gray-800 dark:bg-gray-800/40"
    @submit.prevent="createPlantForNode"
  >
    <h3 class="text-sm font-semibold text-gray-900 dark:text-gray-100">
      Set up plant for {{ node.hardware_uid }}
    </h3>
    <p v-if="actionError" class="text-sm text-red-700 dark:text-red-300">{{ actionError }}</p>
    <div class="grid gap-3 sm:grid-cols-2">
      <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
        Plant name
        <input
          v-model="name"
          type="text"
          required
          placeholder="Basil 1"
          class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
        />
      </label>
      <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
        Species
        <input
          v-model="species"
          type="text"
          required
          placeholder="Ocimum basilicum"
          class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
        />
      </label>
      <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
        Environment
        <select
          v-model="environmentId"
          class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
        >
          <option :value="null">Unplaced</option>
          <option
            v-for="environment in environments"
            :key="environment.id"
            :value="environment.id"
          >
            {{ environment.name }}
          </option>
        </select>
      </label>
      <label class="flex items-center gap-2 self-end pb-1 text-sm font-medium text-gray-700 dark:text-gray-200">
        <input
          v-model="autoWatering"
          type="checkbox"
          class="size-4 rounded border-gray-300 dark:border-gray-600"
        />
        Auto-watering
      </label>
    </div>
    <div class="flex items-center gap-2">
      <button
        type="submit"
        class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
        :disabled="busy"
      >
        {{ busy ? 'Saving…' : 'Create plant' }}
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
