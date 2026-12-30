<script setup lang="ts">
import { computed, nextTick, ref } from 'vue';
import { useRoute } from 'vue-router';
import { CheckIcon, PencilIcon, XMarkIcon } from '@heroicons/vue/24/outline';
import { Environment as EnvironmentService } from '@/api/sdk.gen';
import { environmentPageWidgets } from '@/components/widgets/registries/environment';
import type { WidgetInstance } from '@/components/widgets/types';
import EntityIcon from '@/components/ui/EntityIcon.vue';
import PageTitle from '@/components/ui/PageTitle.vue';
import DataRateBadge from '@/components/widgets/DataRateBadge.vue';
import WidgetBoard from '@/components/widgets/WidgetBoard.vue';
import { useEnvironmentPage } from '@/composables/useEnvironmentPage';
import { apiErrorMessage } from '@/util/apiError';

const route = useRoute();
const id = computed(() => Number.parseInt(route.params.id as string, 10));
const scopeKey = computed(() => `cangrow.environment.v1:${id.value}`);

const { environment, node, loading, error, reload } = useEnvironmentPage(id);

const widgets = computed<WidgetInstance[]>(() =>
  environment.value ? environmentPageWidgets(environment.value, node.value) : [],
);

const editingName = ref(false);
const nameInput = ref('');
const savingName = ref(false);
const renameError = ref<string | null>(null);
const nameInputEl = ref<HTMLInputElement | null>(null);

function startRename(): void {
  if (!environment.value) return;
  nameInput.value = environment.value.name;
  renameError.value = null;
  editingName.value = true;
  void nextTick(() => {
    nameInputEl.value?.focus();
    nameInputEl.value?.select();
  });
}

function cancelRename(): void {
  editingName.value = false;
  renameError.value = null;
}

async function saveRename(): Promise<void> {
  if (!environment.value || savingName.value) return;
  const defaultName = node.value?.name || node.value?.hardware_uid || environment.value.name;
  const name = nameInput.value.trim() || defaultName;
  savingName.value = true;
  renameError.value = null;
  try {
    const { data, error: requestError } = await EnvironmentService.updateEnvironment({
      path: { id: environment.value.id },
      body: { name },
    });
    if (requestError) throw requestError;
    environment.value = data ?? { ...environment.value, name };
    editingName.value = false;
  } catch (err) {
    renameError.value = apiErrorMessage(err, 'Unable to rename the environment.');
  } finally {
    savingName.value = false;
  }
}

</script>

<template>
  <div class="mx-auto w-full max-w-5xl space-y-4 px-4 py-6">
    <PageTitle>
      <template #leading>
        <EntityIcon kind="environment" />
      </template>
      <template #default>
        <form
          v-if="editingName"
          class="flex min-w-0 items-center gap-1"
          @submit.prevent="saveRename"
        >
          <input
            ref="nameInputEl"
            v-model="nameInput"
            type="text"
            aria-label="Environment name"
            :disabled="savingName"
            class="min-w-0 rounded-md border border-gray-300 bg-white px-2 py-1 text-base font-semibold text-gray-900 focus:border-emerald-500 focus:outline-none disabled:opacity-60 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-100"
            @keydown.esc.prevent="cancelRename"
          />
          <button
            type="submit"
            class="btn btn-ghost btn-xs btn-square text-emerald-700 dark:text-emerald-400"
            title="Save name"
            aria-label="Save name"
            :disabled="savingName"
          >
            <CheckIcon class="size-4" />
          </button>
          <button
            type="button"
            class="btn btn-ghost btn-xs btn-square text-gray-600 dark:text-gray-300"
            title="Cancel rename"
            aria-label="Cancel rename"
            :disabled="savingName"
            @click="cancelRename"
          >
            <XMarkIcon class="size-4" />
          </button>
        </form>
        <template v-else>
          <span>{{ environment?.name }}</span>
          <button
            v-if="environment"
            type="button"
            class="btn btn-ghost btn-xs btn-square text-gray-500 dark:text-gray-400"
            title="Rename environment"
            aria-label="Rename environment"
            @click="startRename"
          >
            <PencilIcon class="size-4" />
          </button>
        </template>
      </template>
      <template #meta>
        <span v-if="environment?.descr" class="text-sm font-normal text-gray-500 dark:text-gray-400">
          — {{ environment.descr }}
        </span>
      </template>
      <template #actions>
        <DataRateBadge />
      </template>
    </PageTitle>
    <p v-if="renameError" class="text-sm text-red-700 dark:text-red-300">{{ renameError }}</p>
    <div v-if="loading">Loading...</div>
    <div v-else-if="error">{{ error }}</div>
    <template v-else>
      <WidgetBoard
        :widgets="widgets"
        :scope-key="scopeKey"
        :reconcile-ready="!!environment"
        @changed="reload"
      />
    </template>
  </div>
</template>

<style scoped></style>
