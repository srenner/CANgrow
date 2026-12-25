<script lang="ts">
export type CropFormMode = 'create' | 'edit';

export interface CropFormInitial {
  name?: string | null;
  descr?: string | null;
  batch_number?: string | null;
  crop_type_id?: number | null;
  stage_id?: number | null;
  environment_id?: number | null;
  start_date?: number | null;
  end_date?: number | null;
}

export interface CropFormPayload {
  name: string;
  descr: string;
  batchNumber: string | null;
  cropTypeId: number | null;
  stageId: number | null;
  environmentId: number | null;
  startDate: number | null;
  endDate: number | null;
}
</script>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import type { CropStagePublic, CropTypePublic, EnvironmentPublic } from '@/api/types.gen';
import { dateInputToMs, msToDateInput } from '@/util/dates';

interface CropDraft {
  name: string;
  descr: string;
  batchNumber: string;
  cropTypeId: number | null;
  stageId: number | null;
  environmentId: number | null;
  startDate: string;
  endDate: string;
}

const props = withDefaults(
  defineProps<{
    mode?: CropFormMode;
    initial?: CropFormInitial | null;
    cropTypes?: CropTypePublic[];
    stagesByType?: Record<number, CropStagePublic[]>;
    environments?: EnvironmentPublic[];
    saving?: boolean;
  }>(),
  {
    mode: 'create',
    initial: null,
    cropTypes: () => [],
    stagesByType: () => ({}),
    environments: () => [],
    saving: false,
  },
);

const emit = defineEmits<{
  submit: [payload: CropFormPayload];
  cancel: [];
}>();

function draftFromInitial(initial: CropFormInitial | null): CropDraft {
  return {
    name: initial?.name ?? '',
    descr: initial?.descr ?? '',
    batchNumber: initial?.batch_number ?? '',
    cropTypeId: initial?.crop_type_id ?? null,
    stageId: initial?.stage_id ?? null,
    environmentId: initial?.environment_id ?? null,
    startDate: msToDateInput(initial?.start_date),
    endDate: msToDateInput(initial?.end_date),
  };
}

const draft = ref<CropDraft>(draftFromInitial(props.initial));
const validationError = ref<string | null>(null);

const selectedTypeStages = computed(() => {
  if (draft.value.cropTypeId == null) return [];
  return props.stagesByType[draft.value.cropTypeId] ?? [];
});

watch(
  () => draft.value.cropTypeId,
  (typeId) => {
    const stages = typeId != null ? props.stagesByType[typeId] ?? [] : [];
    draft.value.stageId = stages[0]?.id ?? null;
  },
);

function submit(): void {
  const name = draft.value.name.trim();
  if (!name) {
    validationError.value = 'Crop name is required.';
    return;
  }
  if (props.mode === 'create' && draft.value.cropTypeId == null) {
    validationError.value = 'Choose a crop type.';
    return;
  }
  const startDate = dateInputToMs(draft.value.startDate);
  const endDate = dateInputToMs(draft.value.endDate);
  if (startDate != null && endDate != null && endDate < startDate) {
    validationError.value = 'End date cannot precede start date.';
    return;
  }

  validationError.value = null;
  emit('submit', {
    name,
    descr: draft.value.descr.trim(),
    batchNumber: draft.value.batchNumber.trim() || null,
    cropTypeId: props.mode === 'create' ? draft.value.cropTypeId : null,
    stageId: props.mode === 'create' ? draft.value.stageId : null,
    environmentId: draft.value.environmentId,
    startDate,
    endDate,
  });
}
</script>

<template>
  <form
    class="space-y-3 rounded-lg border border-gray-200 bg-white p-4 shadow-sm dark:border-gray-800 dark:bg-gray-900"
    @submit.prevent="submit"
  >
    <h2 class="text-base font-semibold text-gray-900 dark:text-gray-100">
      {{ mode === 'create' ? 'New crop' : 'Edit crop' }}
    </h2>
    <p
      v-if="validationError"
      class="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300"
    >
      {{ validationError }}
    </p>
    <div class="grid gap-3 sm:grid-cols-2">
      <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
        Name
        <input
          v-model="draft.name"
          type="text"
          required
          class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
        />
      </label>
      <template v-if="mode === 'create'">
        <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
          Crop type
          <select
            v-model="draft.cropTypeId"
            required
            class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
          >
            <option :value="null" disabled>Select a type</option>
            <option v-for="cropType in cropTypes" :key="cropType.id" :value="cropType.id">
              {{ cropType.name }}
            </option>
          </select>
          <span v-if="!cropTypes.length" class="mt-1 block text-xs font-normal text-amber-700 dark:text-amber-400">
            Create a crop type first in the "Crop types &amp; stages" tab.
          </span>
        </label>
        <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
          Starting stage
          <select
            v-model="draft.stageId"
            class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
            :disabled="draft.cropTypeId == null"
          >
            <option :value="null">No stage yet</option>
            <option v-for="stage in selectedTypeStages" :key="stage.id" :value="stage.id">
              {{ stage.name }}
            </option>
          </select>
        </label>
      </template>
      <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
        Environment
        <select
          v-model="draft.environmentId"
          class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
        >
          <option :value="null">Unplaced</option>
          <option v-for="environment in environments" :key="environment.id" :value="environment.id">
            {{ environment.name }}
          </option>
        </select>
      </label>
      <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
        Batch number
        <input
          v-model="draft.batchNumber"
          type="text"
          class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
        />
      </label>
      <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
        Description
        <input
          v-model="draft.descr"
          type="text"
          class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
        />
      </label>
      <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
        Start date
        <input
          v-model="draft.startDate"
          type="date"
          class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
        />
      </label>
      <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
        End date
        <input
          v-model="draft.endDate"
          type="date"
          class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
        />
      </label>
    </div>
    <div class="flex items-center gap-2">
      <button
        type="submit"
        class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
        :disabled="saving"
      >
        {{ saving ? 'Saving…' : mode === 'create' ? 'Create crop' : 'Save' }}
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
