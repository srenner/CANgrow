<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import { RouterLink, useRoute, useRouter } from 'vue-router';
import type {
  CropPublic,
  CropStageHistoryPublic,
  CropStagePublic,
  CropTypePublic,
  EnvironmentPublic,
  PlantPublic,
} from '@/api/types.gen';
import {
  Crop as CropService,
  CropType as CropTypeService,
  Environment as EnvironmentService,
  Plant as PlantService,
} from '@/api/sdk.gen';
import { apiErrorMessage } from '@/util/apiError';
import {
  DAY_MS,
  dateInputToMs,
  formatDate,
  formatDateTime,
  msToDateInput,
} from '@/util/dates';

interface EditDraft {
  name: string;
  descr: string;
  batchNumber: string;
  environmentId: number | null;
  startDate: string;
  endDate: string;
}

const route = useRoute();
const router = useRouter();
const id = computed(() => Number.parseInt(route.params.id as string, 10));

const crop = ref<CropPublic | null>(null);
const cropType = ref<CropTypePublic | null>(null);
const stages = ref<CropStagePublic[]>([]);
const history = ref<CropStageHistoryPublic[]>([]);
const plants = ref<PlantPublic[]>([]);
const environments = ref<EnvironmentPublic[]>([]);
const allCrops = ref<CropPublic[]>([]);
const loading = ref(false);
const error = ref<string | null>(null);
const actionError = ref<string | null>(null);
const busy = ref(false);

const editOpen = ref(false);
const editDraft = ref<EditDraft>({
  name: '',
  descr: '',
  batchNumber: '',
  environmentId: null,
  startDate: '',
  endDate: '',
});
const confirmDelete = ref(false);

const manualStageId = ref<number | null>(null);
const delayDays = ref(1);

const draggingPlantId = ref<number | null>(null);
const dragOver = ref(false);

const currentEntry = computed(
  () => [...history.value].reverse().find((entry) => entry.left_at == null) ?? null,
);
const currentStage = computed(() => {
  if (!currentEntry.value) return null;
  return stages.value.find((stage) => stage.id === currentEntry.value?.stage_id) ?? null;
});
const nextStage = computed(() => {
  if (!currentStage.value) return null;
  const index = stages.value.findIndex((stage) => stage.id === currentStage.value?.id);
  return index >= 0 ? stages.value[index + 1] ?? null : null;
});
const deadline = computed(() => {
  const entry = currentEntry.value;
  if (!entry) return null;
  if (entry.planned_end_at != null) return entry.planned_end_at;
  if (currentStage.value?.duration_days != null) {
    return entry.entered_at + currentStage.value.duration_days * DAY_MS;
  }
  return null;
});

const cropPlants = computed(() =>
  plants.value.filter((plant) => plant.is_active && plant.crop_id === crop.value?.id),
);
const availablePlants = computed(() =>
  plants.value.filter((plant) => plant.is_active && plant.crop_id !== crop.value?.id),
);
const cropNames = computed(
  () => new Map(allCrops.value.map((item) => [item.id, item.name])),
);
const environmentNames = computed(
  () => new Map(environments.value.map((item) => [item.id, item.name])),
);

watch(
  () => currentEntry.value?.stage_id,
  (stageId) => {
    manualStageId.value = stageId ?? null;
  },
  { immediate: true },
);

async function loadHistory(): Promise<void> {
  const result = await CropService.listCropStageHistory({ path: { id: id.value } });
  if (result.error) throw result.error;
  history.value = result.data ?? [];
}

async function loadPlants(): Promise<void> {
  const result = await PlantService.listPlants();
  if (result.error) throw result.error;
  plants.value = result.data ?? [];
}

async function loadAll(): Promise<void> {
  loading.value = true;
  error.value = null;
  try {
    const cropResult = await CropService.getCrop({ path: { id: id.value } });
    if (cropResult.error) throw cropResult.error;
    crop.value = cropResult.data ?? null;
    if (!crop.value) return;

    if (crop.value.crop_type_id != null) {
      const [typeResult, stagesResult] = await Promise.all([
        CropTypeService.getCropType({ path: { id: crop.value.crop_type_id } }),
        CropTypeService.listCropStages({ path: { id: crop.value.crop_type_id } }),
      ]);
      if (typeResult.error) throw typeResult.error;
      if (stagesResult.error) throw stagesResult.error;
      cropType.value = typeResult.data ?? null;
      stages.value = stagesResult.data ?? [];
    } else {
      cropType.value = null;
      stages.value = [];
    }

    const [environmentsResult, cropsResult] = await Promise.all([
      EnvironmentService.listEnvironments(),
      CropService.listCrops(),
      loadHistory(),
      loadPlants(),
    ]);
    if (environmentsResult.error) throw environmentsResult.error;
    if (cropsResult.error) throw cropsResult.error;
    environments.value = environmentsResult.data ?? [];
    allCrops.value = cropsResult.data ?? [];
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to load the crop.');
  } finally {
    loading.value = false;
  }
}

async function refreshState(): Promise<void> {
  await Promise.all([loadHistory(), loadPlants()]);
}

function startEdit(): void {
  if (!crop.value) return;
  editDraft.value = {
    name: crop.value.name ?? '',
    descr: crop.value.descr ?? '',
    batchNumber: crop.value.batch_number ?? '',
    environmentId: crop.value.environment_id,
    startDate: msToDateInput(crop.value.start_date),
    endDate: msToDateInput(crop.value.end_date),
  };
  editOpen.value = true;
  actionError.value = null;
}

async function saveEdit(): Promise<void> {
  const name = editDraft.value.name.trim();
  if (!name) {
    actionError.value = 'Crop name is required.';
    return;
  }
  const startDate = dateInputToMs(editDraft.value.startDate);
  const endDate = dateInputToMs(editDraft.value.endDate);
  if (startDate != null && endDate != null && endDate < startDate) {
    actionError.value = 'End date cannot precede start date.';
    return;
  }

  busy.value = true;
  actionError.value = null;
  try {
    const { error: requestError } = await CropService.updateCrop({
      path: { id: id.value },
      body: {
        name,
        descr: editDraft.value.descr.trim(),
        batch_number: editDraft.value.batchNumber.trim() || null,
        environment_id: editDraft.value.environmentId,
        start_date: startDate,
        end_date: endDate,
      },
    });
    if (requestError) throw requestError;
    editOpen.value = false;
    await loadAll();
  } catch (err) {
    actionError.value = apiErrorMessage(err, 'Unable to save the crop.');
  } finally {
    busy.value = false;
  }
}

async function deleteCrop(): Promise<void> {
  busy.value = true;
  actionError.value = null;
  try {
    const { error: requestError } = await CropService.deleteCrop({ path: { id: id.value } });
    if (requestError) throw requestError;
    await router.push('/crops');
  } catch (err) {
    actionError.value = apiErrorMessage(err, 'Unable to delete the crop.');
  } finally {
    busy.value = false;
  }
}

async function moveToStage(stageId: number, reason: string): Promise<void> {
  busy.value = true;
  actionError.value = null;
  try {
    const { error: requestError } = await CropService.moveCropToStage({
      path: { id: id.value },
      body: { stage_id: stageId, reason },
    });
    if (requestError) throw requestError;
    await refreshState();
  } catch (err) {
    actionError.value = apiErrorMessage(err, 'Unable to move the crop stage.');
  } finally {
    busy.value = false;
  }
}

function pullAhead(): void {
  if (nextStage.value) void moveToStage(nextStage.value.id, 'pulled_ahead');
}

function moveManually(): void {
  if (manualStageId.value != null) {
    void moveToStage(manualStageId.value, 'manual');
  }
}

async function delayStage(): Promise<void> {
  if (!Number.isInteger(delayDays.value) || delayDays.value <= 0) {
    actionError.value = 'Delay must be a whole number of days.';
    return;
  }
  busy.value = true;
  actionError.value = null;
  try {
    const { error: requestError } = await CropService.delayCropStage({
      path: { id: id.value },
      body: { days: delayDays.value },
    });
    if (requestError) throw requestError;
    await refreshState();
  } catch (err) {
    actionError.value = apiErrorMessage(err, 'Unable to delay the stage.');
  } finally {
    busy.value = false;
  }
}

function reasonLabel(reason: string): string {
  if (reason === 'pulled_ahead') return 'Pulled ahead';
  if (reason === 'initial') return 'Initial stage';
  if (reason === 'auto') return 'Auto advanced';
  return 'Manual';
}

function plantLocation(plant: PlantPublic): string {
  if (plant.crop_id != null) {
    const name = cropNames.value.get(plant.crop_id);
    return name ? `In ${name}` : 'In another crop';
  }
  if (plant.environment_id != null) {
    const name = environmentNames.value.get(plant.environment_id);
    return name ? `In ${name}` : 'In an environment';
  }
  return 'Unassigned';
}

function onDragStart(event: Event, plant: PlantPublic): void {
  const dragEvent = event as DragEvent;
  draggingPlantId.value = plant.id;
  if (dragEvent.dataTransfer) {
    dragEvent.dataTransfer.effectAllowed = 'move';
    dragEvent.dataTransfer.setData('text/plain', String(plant.id));
  }
}

function onDragEnd(): void {
  draggingPlantId.value = null;
  dragOver.value = false;
}

async function assignPlant(plantId: number): Promise<void> {
  actionError.value = null;
  try {
    const { error: requestError } = await CropService.assignPlantsToCrop({
      path: { id: id.value },
      body: { plant_ids: [plantId] },
    });
    if (requestError) throw requestError;
    await refreshState();
  } catch (err) {
    actionError.value = apiErrorMessage(err, 'Unable to add the plant to the crop.');
  }
}

function onDrop(event: Event): void {
  const dragEvent = event as DragEvent;
  dragOver.value = false;
  const raw = dragEvent.dataTransfer?.getData('text/plain') || String(draggingPlantId.value ?? '');
  draggingPlantId.value = null;
  const plantId = Number(raw);
  if (!Number.isFinite(plantId) || plantId <= 0) return;
  void assignPlant(plantId);
}

async function removePlant(plantId: number): Promise<void> {
  actionError.value = null;
  try {
    const { error: requestError } = await CropService.removePlantFromCrop({
      path: { id: id.value, plantId },
    });
    if (requestError) throw requestError;
    await refreshState();
  } catch (err) {
    actionError.value = apiErrorMessage(err, 'Unable to remove the plant from the crop.');
  }
}

onMounted(() => {
  void loadAll();
});
</script>

<template>
  <div class="mx-auto w-full max-w-5xl space-y-4 px-4 py-6">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <div class="flex flex-wrap items-center gap-3">
        <RouterLink to="/crops" class="text-sm font-medium text-emerald-700 hover:underline dark:text-emerald-400">
          ← Crops
        </RouterLink>
        <h1 class="text-xl font-semibold text-gray-900 dark:text-gray-100">
          {{ crop?.name ?? 'Crop' }}
        </h1>
        <span v-if="cropType" class="text-sm text-gray-500 dark:text-gray-400">
          {{ cropType.name }}
        </span>
      </div>
      <div v-if="crop" class="flex flex-wrap items-center gap-2">
        <button
          type="button"
          class="rounded-md border border-gray-300 px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50 dark:border-gray-700 dark:text-gray-200 dark:hover:bg-gray-800"
          @click="startEdit"
        >
          Edit
        </button>
        <template v-if="confirmDelete">
          <span class="text-xs text-gray-500 dark:text-gray-400">Delete crop?</span>
          <button
            type="button"
            class="rounded bg-red-600 px-2 py-1 text-xs font-medium text-white hover:bg-red-700 disabled:opacity-60"
            :disabled="busy"
            @click="deleteCrop"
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
          class="rounded-md border border-red-200 px-3 py-1.5 text-sm font-medium text-red-700 hover:bg-red-50 dark:border-red-900/60 dark:text-red-300 dark:hover:bg-red-950/30"
          @click="confirmDelete = true"
        >
          Delete
        </button>
      </div>
    </div>

    <p v-if="loading && !crop" class="text-sm text-gray-500 dark:text-gray-400">Loading crop…</p>
    <p v-if="error" class="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
      {{ error }}
    </p>
    <p v-if="actionError" class="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
      {{ actionError }}
    </p>

    <form
      v-if="editOpen"
      class="space-y-3 rounded-lg border border-gray-200 bg-white p-4 shadow-sm dark:border-gray-800 dark:bg-gray-900"
      @submit.prevent="saveEdit"
    >
      <h2 class="text-base font-semibold text-gray-900 dark:text-gray-100">Edit crop</h2>
      <div class="grid gap-3 sm:grid-cols-2">
        <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
          Name
          <input
            v-model="editDraft.name"
            type="text"
            required
            class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
          />
        </label>
        <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
          Environment
          <select
            v-model="editDraft.environmentId"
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
            v-model="editDraft.batchNumber"
            type="text"
            class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
          />
        </label>
        <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
          Description
          <input
            v-model="editDraft.descr"
            type="text"
            class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
          />
        </label>
        <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
          Start date
          <input
            v-model="editDraft.startDate"
            type="date"
            class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
          />
        </label>
        <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
          End date
          <input
            v-model="editDraft.endDate"
            type="date"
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
          {{ busy ? 'Saving…' : 'Save' }}
        </button>
        <button
          type="button"
          class="text-sm font-medium text-gray-600 hover:underline dark:text-gray-300"
          @click="editOpen = false"
        >
          Cancel
        </button>
      </div>
    </form>

    <template v-if="crop">
      <section class="rounded-lg border border-gray-200 bg-white p-4 shadow-sm dark:border-gray-800 dark:bg-gray-900">
        <h2 class="text-sm font-semibold tracking-wide text-gray-600 uppercase dark:text-gray-300">
          Current stage
        </h2>

        <template v-if="currentStage && currentEntry">
          <div class="mt-2 flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <p class="text-lg font-semibold text-gray-900 dark:text-gray-100">
              {{ currentStage.name }}
            </p>
            <span class="text-xs text-gray-500 dark:text-gray-400">
              Entered {{ formatDateTime(currentEntry.entered_at) }}
            </span>
          </div>
          <p v-if="currentStage.descr" class="mt-1 text-sm text-gray-600 dark:text-gray-400">
            {{ currentStage.descr }}
          </p>
          <p class="mt-2 text-xs text-gray-500 dark:text-gray-400">
            <span v-if="deadline != null">
              {{ currentEntry.planned_end_at != null ? 'Delayed until' : 'Next stage due' }}
              {{ formatDateTime(deadline) }}
            </span>
            <span v-else>Manual stage — no automatic advance.</span>
            <span v-if="nextStage"> · Next: {{ nextStage.name }}</span>
            <span v-else> · Final stage</span>
          </p>

          <div class="mt-4 flex flex-wrap items-end gap-3">
            <button
              v-if="nextStage"
              type="button"
              class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
              :disabled="busy"
              @click="pullAhead"
            >
              Pull ahead to {{ nextStage.name }}
            </button>

            <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
              Move to stage
              <select
                v-model="manualStageId"
                class="mt-1 block rounded-md border border-gray-300 bg-white px-2 py-1 text-sm dark:border-gray-700 dark:bg-gray-800"
              >
                <option v-for="stage in stages" :key="stage.id" :value="stage.id">
                  {{ stage.name }}
                </option>
              </select>
            </label>
            <button
              type="button"
              class="rounded-md border border-gray-300 px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-60 dark:border-gray-700 dark:text-gray-200 dark:hover:bg-gray-800"
              :disabled="busy || manualStageId == null || manualStageId === currentStage.id"
              @click="moveManually"
            >
              Move
            </button>

            <template v-if="nextStage">
              <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
                Delay (days)
                <input
                  v-model.number="delayDays"
                  type="number"
                  min="1"
                  step="1"
                  class="mt-1 block w-24 rounded-md border border-gray-300 bg-white px-2 py-1 text-sm dark:border-gray-700 dark:bg-gray-800"
                />
              </label>
              <button
                type="button"
                class="rounded-md border border-amber-300 px-3 py-1.5 text-sm font-medium text-amber-800 hover:bg-amber-50 disabled:opacity-60 dark:border-amber-800 dark:text-amber-300 dark:hover:bg-amber-950/30"
                :disabled="busy"
                @click="delayStage"
              >
                Delay
              </button>
            </template>
          </div>
        </template>

        <template v-else>
          <p class="mt-2 text-sm text-gray-500 dark:text-gray-400">
            This crop has no stage yet.
          </p>
          <div v-if="stages.length" class="mt-3 flex flex-wrap items-end gap-3">
            <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
              Starting stage
              <select
                v-model="manualStageId"
                class="mt-1 block rounded-md border border-gray-300 bg-white px-2 py-1 text-sm dark:border-gray-700 dark:bg-gray-800"
              >
                <option v-for="stage in stages" :key="stage.id" :value="stage.id">
                  {{ stage.name }}
                </option>
              </select>
            </label>
            <button
              type="button"
              class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
              :disabled="busy || manualStageId == null"
              @click="moveManually"
            >
              Start stage
            </button>
          </div>
        </template>
      </section>

      <section class="rounded-lg border border-gray-200 bg-white p-4 shadow-sm dark:border-gray-800 dark:bg-gray-900">
        <h2 class="text-sm font-semibold tracking-wide text-gray-600 uppercase dark:text-gray-300">
          Stage history
        </h2>
        <p v-if="!history.length" class="mt-2 text-sm text-gray-500 dark:text-gray-400">
          No stage history yet.
        </p>
        <ol v-else class="mt-3 space-y-2">
          <li
            v-for="entry in history"
            :key="entry.id"
            class="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 border-b border-gray-100 pb-2 text-sm last:border-b-0 last:pb-0 dark:border-gray-800"
          >
            <span class="font-medium text-gray-900 dark:text-gray-100">
              {{ entry.stage_name ?? `Stage ${entry.stage_id}` }}
            </span>
            <span class="text-xs text-gray-500 dark:text-gray-400">
              {{ formatDateTime(entry.entered_at) }}
              –
              {{ entry.left_at != null ? formatDateTime(entry.left_at) : 'now' }}
              · {{ reasonLabel(entry.reason) }}
              <span v-if="entry.planned_end_at != null"> · delayed to {{ formatDateTime(entry.planned_end_at) }}</span>
            </span>
          </li>
        </ol>
      </section>

      <section class="space-y-3">
        <div class="flex flex-wrap items-baseline justify-between gap-2">
          <h2 class="text-sm font-semibold tracking-wide text-gray-600 uppercase dark:text-gray-300">
            Plants in this crop
          </h2>
          <span class="text-xs text-gray-500 dark:text-gray-400">
            {{ cropPlants.length }} {{ cropPlants.length === 1 ? 'plant' : 'plants' }}
          </span>
        </div>

        <div
          class="rounded-lg border-2 border-dashed p-4 transition-colors"
          :class="
            dragOver
              ? 'border-emerald-500 bg-emerald-50 dark:border-emerald-400 dark:bg-emerald-950/40'
              : 'border-gray-300 bg-white dark:border-gray-700 dark:bg-gray-900'
          "
          @dragover.prevent="dragOver = true"
          @dragleave="dragOver = false"
          @drop.prevent="onDrop"
        >
          <p v-if="!cropPlants.length" class="text-center text-sm text-gray-500 dark:text-gray-400">
            No plants in this crop yet. Drag a plant here to add it.
          </p>
          <ul v-else class="space-y-2">
            <li
              v-for="plant in cropPlants"
              :key="plant.id"
              class="flex flex-wrap items-center justify-between gap-2 rounded-md border border-gray-200 bg-gray-50 px-3 py-2 dark:border-gray-800 dark:bg-gray-800/60"
            >
              <div>
                <p class="text-sm font-semibold text-gray-900 dark:text-gray-100">{{ plant.name }}</p>
                <p class="text-xs text-gray-500 dark:text-gray-400">{{ plant.species }}</p>
              </div>
              <button
                type="button"
                class="text-xs font-medium text-red-600 hover:underline dark:text-red-400"
                @click="removePlant(plant.id)"
              >
                Remove
              </button>
            </li>
          </ul>
          <p v-if="cropPlants.length" class="mt-2 text-center text-xs text-gray-400 dark:text-gray-500">
            Drop another plant here to move it into this crop.
          </p>
        </div>

        <div class="rounded-lg border border-gray-200 bg-white p-4 shadow-sm dark:border-gray-800 dark:bg-gray-900">
          <h3 class="text-sm font-semibold text-gray-900 dark:text-gray-100">Available plants</h3>
          <p class="mt-1 text-xs text-gray-500 dark:text-gray-400">
            Drag a plant into the crop above. Plants from other crops are moved.
          </p>
          <p v-if="!availablePlants.length" class="mt-3 text-sm text-gray-500 dark:text-gray-400">
            No other active plants.
          </p>
          <ul v-else class="mt-3 grid gap-2 sm:grid-cols-2">
            <li
              v-for="plant in availablePlants"
              :key="plant.id"
              draggable="true"
              class="flex cursor-grab flex-wrap items-center justify-between gap-2 rounded-md border border-gray-200 px-3 py-2 active:cursor-grabbing dark:border-gray-800"
              @dragstart="onDragStart($event, plant)"
              @dragend="onDragEnd"
            >
              <div>
                <p class="text-sm font-semibold text-gray-900 dark:text-gray-100">{{ plant.name }}</p>
                <p class="text-xs text-gray-500 dark:text-gray-400">{{ plant.species }}</p>
              </div>
              <span class="text-xs text-gray-500 dark:text-gray-400">{{ plantLocation(plant) }}</span>
            </li>
          </ul>
        </div>
      </section>

      <p v-if="crop.start_date != null || crop.end_date != null" class="text-xs text-gray-500 dark:text-gray-400">
        <span v-if="crop.start_date != null">Started {{ formatDate(crop.start_date) }}</span>
        <span v-if="crop.end_date != null"> · Ends {{ formatDate(crop.end_date) }}</span>
      </p>
    </template>
  </div>
</template>
