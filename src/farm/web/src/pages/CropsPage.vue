<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import { RouterLink } from 'vue-router';
import type {
  CropPublic,
  CropStageHistoryPublic,
  CropStagePublic,
  CropTypePublic,
  EnvironmentPublic,
} from '@/api/types.gen';
import {
  Crop as CropService,
  CropType as CropTypeService,
  Environment as EnvironmentService,
} from '@/api/sdk.gen';
import CropTypeManager from '@/components/CropTypeManager.vue';
import { apiErrorMessage } from '@/util/apiError';
import { dateInputToMs, formatDate } from '@/util/dates';

type Tab = 'crops' | 'types';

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

function blankDraft(): CropDraft {
  return {
    name: '',
    descr: '',
    batchNumber: '',
    cropTypeId: null,
    stageId: null,
    environmentId: null,
    startDate: '',
    endDate: '',
  };
}

const activeTab = ref<Tab>('crops');
const crops = ref<CropPublic[]>([]);
const cropTypes = ref<CropTypePublic[]>([]);
const environments = ref<EnvironmentPublic[]>([]);
const stagesByType = ref<Record<number, CropStagePublic[]>>({});
const histories = ref<Record<number, CropStageHistoryPublic[]>>({});
const loading = ref(false);
const error = ref<string | null>(null);

const formOpen = ref(false);
const saving = ref(false);
const draft = ref<CropDraft>(blankDraft());

const selectedTypeStages = computed(() => {
  if (draft.value.cropTypeId == null) return [];
  return stagesByType.value[draft.value.cropTypeId] ?? [];
});

const typeNames = computed(
  () => new Map(cropTypes.value.map((cropType) => [cropType.id, cropType.name])),
);
const environmentNames = computed(
  () => new Map(environments.value.map((environment) => [environment.id, environment.name])),
);

watch(
  () => draft.value.cropTypeId,
  (typeId) => {
    const stages = typeId != null ? stagesByType.value[typeId] ?? [] : [];
    draft.value.stageId = stages[0]?.id ?? null;
  },
);

async function loadCropStages(): Promise<void> {
  const entries = await Promise.all(
    cropTypes.value.map(async (cropType) => {
      const result = await CropTypeService.listCropStages({ path: { id: cropType.id } });
      return [cropType.id, result.error ? [] : result.data ?? []] as const;
    }),
  );
  stagesByType.value = Object.fromEntries(entries);
}

async function loadHistories(): Promise<void> {
  const entries = await Promise.all(
    crops.value.map(async (crop) => {
      const result = await CropService.listCropStageHistory({ path: { id: crop.id } });
      return [crop.id, result.error ? [] : result.data ?? []] as const;
    }),
  );
  histories.value = Object.fromEntries(entries);
}

async function loadAll(): Promise<void> {
  loading.value = true;
  error.value = null;
  try {
    const cropsResult = await CropService.listCrops();
    if (cropsResult.error) throw cropsResult.error;
    crops.value = cropsResult.data ?? [];

    const typesResult = await CropTypeService.listCropTypes();
    if (typesResult.error) throw typesResult.error;
    cropTypes.value = typesResult.data ?? [];

    const environmentsResult = await EnvironmentService.listEnvironments();
    if (environmentsResult.error) throw environmentsResult.error;
    environments.value = environmentsResult.data ?? [];

    await Promise.all([loadCropStages(), loadHistories()]);
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to load crops.');
  } finally {
    loading.value = false;
  }
}

function currentStageFor(cropId: number): CropStageHistoryPublic | null {
  const entries = histories.value[cropId] ?? [];
  return [...entries].reverse().find((entry) => entry.left_at == null) ?? null;
}

function typeName(crop: CropPublic): string {
  if (crop.crop_type_id == null) return 'No type';
  return typeNames.value.get(crop.crop_type_id) ?? 'Unknown type';
}

function environmentName(crop: CropPublic): string | null {
  if (crop.environment_id == null) return null;
  return environmentNames.value.get(crop.environment_id) ?? null;
}

function startCreate(): void {
  draft.value = blankDraft();
  formOpen.value = true;
  error.value = null;
}

function cancelCreate(): void {
  formOpen.value = false;
  draft.value = blankDraft();
  error.value = null;
}

async function createCrop(): Promise<void> {
  const name = draft.value.name.trim();
  if (!name) {
    error.value = 'Crop name is required.';
    return;
  }
  if (draft.value.cropTypeId == null) {
    error.value = 'Choose a crop type.';
    return;
  }
  const startDate = dateInputToMs(draft.value.startDate);
  const endDate = dateInputToMs(draft.value.endDate);
  if (startDate != null && endDate != null && endDate < startDate) {
    error.value = 'End date cannot precede start date.';
    return;
  }

  saving.value = true;
  error.value = null;
  try {
    const { error: requestError } = await CropService.createCrop({
      body: {
        name,
        descr: draft.value.descr.trim(),
        batch_number: draft.value.batchNumber.trim() || null,
        start_date: startDate,
        end_date: endDate,
        environment_id: draft.value.environmentId,
        crop_type_id: draft.value.cropTypeId,
        stage_id: draft.value.stageId,
      },
    });
    if (requestError) throw requestError;
    formOpen.value = false;
    draft.value = blankDraft();
    await loadAll();
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to create the crop.');
  } finally {
    saving.value = false;
  }
}

function switchTab(tab: Tab): void {
  if (activeTab.value === tab) return;
  activeTab.value = tab;
  if (tab === 'crops') {
    void loadAll();
  }
}

onMounted(() => {
  void loadAll();
});
</script>

<template>
  <div class="mx-auto w-full max-w-5xl space-y-4 px-4 py-6">
    <div class="flex flex-wrap items-baseline justify-between gap-2">
      <h1><strong>CROPS</strong></h1>
      <div class="flex items-center gap-2">
        <span
          v-if="!loading && activeTab === 'crops'"
          class="inline-flex items-center rounded-full bg-gray-100 px-2.5 py-0.5 text-xs font-medium tracking-wide text-gray-600 uppercase dark:bg-gray-800 dark:text-gray-300"
        >
          {{ crops.length }} {{ crops.length === 1 ? 'crop' : 'crops' }}
        </span>
      </div>
    </div>

    <div class="flex items-center gap-2 border-b border-gray-200 dark:border-gray-800">
      <button
        type="button"
        class="border-b-2 px-3 py-2 text-sm font-medium"
        :class="
          activeTab === 'crops'
            ? 'border-emerald-600 text-emerald-700 dark:border-emerald-400 dark:text-emerald-400'
            : 'border-transparent text-gray-600 hover:text-gray-900 dark:text-gray-400 dark:hover:text-gray-100'
        "
        @click="switchTab('crops')"
      >
        Crops
      </button>
      <button
        type="button"
        class="border-b-2 px-3 py-2 text-sm font-medium"
        :class="
          activeTab === 'types'
            ? 'border-emerald-600 text-emerald-700 dark:border-emerald-400 dark:text-emerald-400'
            : 'border-transparent text-gray-600 hover:text-gray-900 dark:text-gray-400 dark:hover:text-gray-100'
        "
        @click="switchTab('types')"
      >
        Crop types &amp; stages
      </button>
    </div>

    <CropTypeManager v-if="activeTab === 'types'" />

    <template v-else>
      <div class="flex flex-wrap items-center justify-between gap-2">
        <p v-if="error" class="text-sm text-red-700 dark:text-red-300">{{ error }}</p>
        <button
          type="button"
          class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700"
          @click="startCreate"
        >
          New crop
        </button>
      </div>

      <form
        v-if="formOpen"
        class="space-y-3 rounded-lg border border-gray-200 bg-white p-4 shadow-sm dark:border-gray-800 dark:bg-gray-900"
        @submit.prevent="createCrop"
      >
        <h2 class="text-base font-semibold text-gray-900 dark:text-gray-100">New crop</h2>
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
            {{ saving ? 'Saving…' : 'Create crop' }}
          </button>
          <button
            type="button"
            class="text-sm font-medium text-gray-600 hover:underline dark:text-gray-300"
            @click="cancelCreate"
          >
            Cancel
          </button>
        </div>
      </form>

      <p v-if="loading" class="rounded-lg border border-gray-200 bg-white px-4 py-6 text-sm text-gray-500 shadow-sm dark:border-gray-800 dark:bg-gray-900 dark:text-gray-400">
        Loading crops…
      </p>
      <div
        v-else-if="!crops.length && !formOpen"
        class="rounded-lg border border-dashed border-gray-300 bg-white px-4 py-10 text-center shadow-sm dark:border-gray-700 dark:bg-gray-900"
      >
        <p class="text-sm font-medium text-gray-900 dark:text-gray-100">No crops yet.</p>
        <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
          Create a crop type, define its stages, then add your first crop.
        </p>
      </div>
      <div v-else class="space-y-3">
        <article
          v-for="crop in crops"
          :key="crop.id"
          class="flex flex-col gap-3 rounded-lg border border-gray-200 bg-white p-4 shadow-sm dark:border-gray-800 dark:bg-gray-900 sm:flex-row sm:items-center sm:justify-between"
        >
          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
              <h2 class="text-lg font-semibold text-gray-900 dark:text-gray-100">
                {{ crop.name }}
              </h2>
              <span class="text-sm text-gray-500 dark:text-gray-400">{{ typeName(crop) }}</span>
              <span
                v-if="currentStageFor(crop.id)"
                class="inline-flex items-center rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300"
              >
                {{ currentStageFor(crop.id)?.stage_name ?? 'Stage' }}
              </span>
              <span
                v-else
                class="inline-flex items-center rounded-full bg-gray-100 px-2 py-0.5 text-xs font-medium text-gray-600 dark:bg-gray-800 dark:text-gray-300"
              >
                No stage
              </span>
            </div>
            <p v-if="crop.descr" class="mt-1 text-sm text-gray-600 dark:text-gray-400">
              {{ crop.descr }}
            </p>
            <p class="mt-1 text-xs text-gray-500 dark:text-gray-400">
              <span v-if="environmentName(crop)">{{ environmentName(crop) }}</span>
              <span v-else>Unplaced</span>
              <span v-if="crop.batch_number"> · Batch {{ crop.batch_number }}</span>
              <span v-if="crop.start_date != null"> · {{ formatDate(crop.start_date) }}</span>
              <span v-if="crop.end_date != null"> – {{ formatDate(crop.end_date) }}</span>
            </p>
          </div>
          <RouterLink
            :to="`/crop/${crop.id}`"
            class="inline-flex shrink-0 items-center justify-center rounded-md border border-gray-200 bg-gray-50 px-3 py-1.5 text-sm font-medium text-gray-700 transition hover:border-emerald-300 hover:bg-emerald-50 hover:text-emerald-800 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 dark:hover:border-emerald-700 dark:hover:bg-emerald-950/40 dark:hover:text-emerald-300"
          >
            Open
          </RouterLink>
        </article>
      </div>
    </template>
  </div>
</template>
