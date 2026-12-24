<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import type { CropStagePublic, CropTypePublic } from '@/api/types.gen';
import { CropType as CropTypeService } from '@/api/sdk.gen';
import ScheduleEditor from '@/components/ScheduleEditor.vue';
import { apiErrorMessage } from '@/util/apiError';

const emit = defineEmits<{ changed: [] }>();

const cropTypes = ref<CropTypePublic[]>([]);
const selectedTypeId = ref<number | null>(null);
const stages = ref<CropStagePublic[]>([]);
const loading = ref(false);
const stagesLoading = ref(false);
const error = ref<string | null>(null);

const typeFormOpen = ref(false);
const editingTypeId = ref<number | null>(null);
const typeDraft = ref({ name: '', descr: '' });
const savingType = ref(false);
const confirmDeleteTypeId = ref<number | null>(null);
const deletingTypeId = ref<number | null>(null);

const stageFormOpen = ref(false);
const editingStageId = ref<number | null>(null);
const stageDraft = ref({ name: '', descr: '', durationDays: '' });
const savingStage = ref(false);
const confirmDeleteStageId = ref<number | null>(null);
const deletingStageId = ref<number | null>(null);
const scheduleStageId = ref<number | null>(null);

const selectedType = computed(
  () => cropTypes.value.find((cropType) => cropType.id === selectedTypeId.value) ?? null,
);
const scheduleStage = computed(
  () => stages.value.find((stage) => stage.id === scheduleStageId.value) ?? null,
);

async function loadTypes(): Promise<void> {
  loading.value = true;
  error.value = null;
  try {
    const { data, error: requestError } = await CropTypeService.listCropTypes();
    if (requestError) throw requestError;
    cropTypes.value = data ?? [];
    if (
      selectedTypeId.value != null &&
      !cropTypes.value.some((cropType) => cropType.id === selectedTypeId.value)
    ) {
      selectedTypeId.value = null;
    }
    if (selectedTypeId.value == null && cropTypes.value.length > 0) {
      selectedTypeId.value = cropTypes.value[0]!.id;
    }
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to load crop types.');
  } finally {
    loading.value = false;
  }
}

async function loadStages(): Promise<void> {
  if (selectedTypeId.value == null) {
    stages.value = [];
    return;
  }
  stagesLoading.value = true;
  try {
    const { data, error: requestError } = await CropTypeService.listCropStages({
      path: { id: selectedTypeId.value },
    });
    if (requestError) throw requestError;
    stages.value = data ?? [];
    if (
      scheduleStageId.value != null &&
      !stages.value.some((stage) => stage.id === scheduleStageId.value)
    ) {
      scheduleStageId.value = null;
    }
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to load stages.');
  } finally {
    stagesLoading.value = false;
  }
}

watch(selectedTypeId, () => {
  typeFormOpen.value = false;
  editingTypeId.value = null;
  confirmDeleteTypeId.value = null;
  stageFormOpen.value = false;
  editingStageId.value = null;
  confirmDeleteStageId.value = null;
  scheduleStageId.value = null;
  error.value = null;
  void loadStages();
});

function startCreateType(): void {
  editingTypeId.value = null;
  typeDraft.value = { name: '', descr: '' };
  typeFormOpen.value = true;
  error.value = null;
}

function startEditType(cropType: CropTypePublic): void {
  editingTypeId.value = cropType.id;
  typeDraft.value = { name: cropType.name, descr: cropType.descr ?? '' };
  typeFormOpen.value = true;
  error.value = null;
}

function cancelTypeForm(): void {
  typeFormOpen.value = false;
  editingTypeId.value = null;
  error.value = null;
}

async function saveType(): Promise<void> {
  const name = typeDraft.value.name.trim();
  if (!name) {
    error.value = 'Crop type name is required.';
    return;
  }

  savingType.value = true;
  error.value = null;
  const body = { name, descr: typeDraft.value.descr.trim() };
  try {
    const creating = editingTypeId.value == null;
    const result = creating
      ? await CropTypeService.createCropType({ body })
      : await CropTypeService.updateCropType({
          path: { id: editingTypeId.value as number },
          body,
        });
    if (result.error) throw result.error;
    if (creating && result.data) {
      selectedTypeId.value = result.data.id;
    }
    typeFormOpen.value = false;
    editingTypeId.value = null;
    await loadTypes();
    emit('changed');
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to save the crop type.');
  } finally {
    savingType.value = false;
  }
}

async function confirmDeleteType(cropType: CropTypePublic): Promise<void> {
  deletingTypeId.value = cropType.id;
  error.value = null;
  try {
    const { error: requestError } = await CropTypeService.deleteCropType({
      path: { id: cropType.id },
    });
    if (requestError) throw requestError;
    confirmDeleteTypeId.value = null;
    await loadTypes();
    emit('changed');
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to delete the crop type.');
  } finally {
    deletingTypeId.value = null;
  }
}

function startCreateStage(): void {
  editingStageId.value = null;
  stageDraft.value = { name: '', descr: '', durationDays: '' };
  stageFormOpen.value = true;
  error.value = null;
}

function startEditStage(stage: CropStagePublic): void {
  editingStageId.value = stage.id;
  stageDraft.value = {
    name: stage.name,
    descr: stage.descr ?? '',
    durationDays: stage.duration_days != null ? String(stage.duration_days) : '',
  };
  stageFormOpen.value = true;
  error.value = null;
}

function cancelStageForm(): void {
  stageFormOpen.value = false;
  editingStageId.value = null;
  error.value = null;
}

async function saveStage(): Promise<void> {
  if (selectedTypeId.value == null) return;
  const name = stageDraft.value.name.trim();
  if (!name) {
    error.value = 'Stage name is required.';
    return;
  }

  const rawDuration = stageDraft.value.durationDays.trim();
  let durationDays: number | null = null;
  if (rawDuration !== '') {
    const parsed = Number(rawDuration);
    if (!Number.isInteger(parsed) || parsed <= 0) {
      error.value = 'Duration must be a whole number of days greater than zero.';
      return;
    }
    durationDays = parsed;
  }

  savingStage.value = true;
  error.value = null;
  const body = {
    name,
    descr: stageDraft.value.descr.trim(),
    duration_days: durationDays,
  };
  try {
    const result =
      editingStageId.value == null
        ? await CropTypeService.createCropStage({
            path: { id: selectedTypeId.value },
            body,
          })
        : await CropTypeService.updateCropStage({
            path: { id: editingStageId.value },
            body,
          });
    if (result.error) throw result.error;
    stageFormOpen.value = false;
    editingStageId.value = null;
    await loadStages();
    emit('changed');
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to save the stage.');
  } finally {
    savingStage.value = false;
  }
}

async function confirmDeleteStage(stage: CropStagePublic): Promise<void> {
  deletingStageId.value = stage.id;
  error.value = null;
  try {
    const { error: requestError } = await CropTypeService.deleteCropStage({
      path: { id: stage.id },
    });
    if (requestError) throw requestError;
    confirmDeleteStageId.value = null;
    if (scheduleStageId.value === stage.id) scheduleStageId.value = null;
    await loadStages();
    emit('changed');
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to delete the stage.');
  } finally {
    deletingStageId.value = null;
  }
}

async function moveStage(index: number, direction: -1 | 1): Promise<void> {
  const targetIndex = index + direction;
  const current = stages.value[index];
  const other = stages.value[targetIndex];
  if (!current || !other) return;

  const reordered = [...stages.value];
  reordered[index] = other;
  reordered[targetIndex] = current;

  error.value = null;
  try {
    for (const [order, stage] of reordered.entries()) {
      if (stage.sort_order === order) continue;
      const result = await CropTypeService.updateCropStage({
        path: { id: stage.id },
        body: { sort_order: order },
      });
      if (result.error) throw result.error;
    }
    await loadStages();
    emit('changed');
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to reorder stages.');
    await loadStages();
  }
}

function toggleSchedule(stage: CropStagePublic): void {
  scheduleStageId.value = scheduleStageId.value === stage.id ? null : stage.id;
}

async function onScheduleSaved(): Promise<void> {
  await loadStages();
  emit('changed');
}

onMounted(() => {
  void loadTypes();
});
</script>

<template>
  <div class="space-y-4">
    <p v-if="error" class="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
      {{ error }}
    </p>

    <div class="grid gap-4 md:grid-cols-[minmax(0,18rem)_1fr]">
      <section class="space-y-3">
        <div class="flex items-center justify-between gap-2">
          <h2 class="text-sm font-semibold tracking-wide text-gray-600 uppercase dark:text-gray-300">
            Crop types
          </h2>
          <button
            type="button"
            class="rounded-md bg-emerald-600 px-2.5 py-1 text-sm font-medium text-white hover:bg-emerald-700"
            @click="startCreateType"
          >
            New type
          </button>
        </div>

        <form
          v-if="typeFormOpen"
          class="space-y-2 rounded-md border border-gray-200 p-3 dark:border-gray-800"
          @submit.prevent="saveType"
        >
          <h3 class="text-sm font-semibold text-gray-900 dark:text-gray-100">
            {{ editingTypeId == null ? 'New crop type' : 'Edit crop type' }}
          </h3>
          <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
            Name
            <input
              v-model="typeDraft.name"
              type="text"
              required
              class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
            />
          </label>
          <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
            Description
            <input
              v-model="typeDraft.descr"
              type="text"
              class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
            />
          </label>
          <div class="flex items-center gap-2">
            <button
              type="submit"
              class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
              :disabled="savingType"
            >
              {{ savingType ? 'Saving…' : 'Save' }}
            </button>
            <button
              type="button"
              class="text-sm font-medium text-gray-600 hover:underline dark:text-gray-300"
              @click="cancelTypeForm"
            >
              Cancel
            </button>
          </div>
        </form>

        <p v-if="loading" class="text-sm text-gray-500 dark:text-gray-400">Loading…</p>
        <p v-else-if="!cropTypes.length" class="text-sm text-gray-500 dark:text-gray-400">
          No crop types yet. Create one to define its stages.
        </p>
        <ul v-else class="space-y-2">
          <li
            v-for="cropType in cropTypes"
            :key="cropType.id"
            class="rounded-md border p-3"
            :class="
              cropType.id === selectedTypeId
                ? 'border-emerald-400 bg-emerald-50/60 dark:border-emerald-700 dark:bg-emerald-950/30'
                : 'border-gray-200 dark:border-gray-800'
            "
          >
            <button
              type="button"
              class="block w-full text-left"
              @click="selectedTypeId = cropType.id"
            >
              <span class="text-sm font-semibold text-gray-900 dark:text-gray-100">{{ cropType.name }}</span>
              <span v-if="cropType.descr" class="mt-0.5 block text-xs text-gray-500 dark:text-gray-400">
                {{ cropType.descr }}
              </span>
            </button>
            <div class="mt-2 flex flex-wrap items-center gap-2 text-xs">
              <button type="button" class="font-medium text-emerald-700 hover:underline dark:text-emerald-400" @click="startEditType(cropType)">
                Edit
              </button>
              <template v-if="confirmDeleteTypeId === cropType.id">
                <span class="text-gray-500 dark:text-gray-400">Delete?</span>
                <button
                  type="button"
                  class="rounded bg-red-600 px-2 py-0.5 font-medium text-white hover:bg-red-700 disabled:opacity-60"
                  :disabled="deletingTypeId === cropType.id"
                  @click="confirmDeleteType(cropType)"
                >
                  {{ deletingTypeId === cropType.id ? 'Deleting…' : 'Confirm' }}
                </button>
                <button type="button" class="text-gray-600 hover:underline dark:text-gray-300" @click="confirmDeleteTypeId = null">
                  Cancel
                </button>
              </template>
              <button
                v-else
                type="button"
                class="font-medium text-red-600 hover:underline dark:text-red-400"
                @click="confirmDeleteTypeId = cropType.id"
              >
                Delete
              </button>
            </div>
          </li>
        </ul>
      </section>

      <section class="space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 class="text-sm font-semibold tracking-wide text-gray-600 uppercase dark:text-gray-300">
              Stages
            </h2>
            <p v-if="selectedType" class="text-sm text-gray-500 dark:text-gray-400">
              {{ selectedType.name }}
            </p>
          </div>
          <button
            type="button"
            class="rounded-md border border-gray-300 px-2.5 py-1 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50 dark:border-gray-700 dark:text-gray-200 dark:hover:bg-gray-800"
            :disabled="selectedTypeId == null"
            @click="startCreateStage"
          >
            Add stage
          </button>
        </div>

        <p v-if="selectedTypeId == null" class="text-sm text-gray-500 dark:text-gray-400">
          Select or create a crop type to manage its stages.
        </p>
        <template v-else>
          <form
            v-if="stageFormOpen"
            class="space-y-2 rounded-md border border-gray-200 p-3 dark:border-gray-800"
            @submit.prevent="saveStage"
          >
            <h3 class="text-sm font-semibold text-gray-900 dark:text-gray-100">
              {{ editingStageId == null ? 'New stage' : 'Edit stage' }}
            </h3>
            <div class="grid gap-3 sm:grid-cols-2">
              <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
                Name
                <input
                  v-model="stageDraft.name"
                  type="text"
                  required
                  class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
                />
              </label>
              <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
                Duration (days, optional)
                <input
                  v-model="stageDraft.durationDays"
                  type="number"
                  min="1"
                  step="1"
                  placeholder="Manual only"
                  class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
                />
              </label>
              <label class="block text-sm font-medium text-gray-700 dark:text-gray-200 sm:col-span-2">
                Description
                <input
                  v-model="stageDraft.descr"
                  type="text"
                  class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
                />
              </label>
            </div>
            <div class="flex items-center gap-2">
              <button
                type="submit"
                class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
                :disabled="savingStage"
              >
                {{ savingStage ? 'Saving…' : 'Save' }}
              </button>
              <button
                type="button"
                class="text-sm font-medium text-gray-600 hover:underline dark:text-gray-300"
                @click="cancelStageForm"
              >
                Cancel
              </button>
            </div>
          </form>

          <p v-if="stagesLoading" class="text-sm text-gray-500 dark:text-gray-400">Loading stages…</p>
          <p v-else-if="!stages.length" class="rounded-md border border-dashed border-gray-300 p-4 text-sm text-gray-500 dark:border-gray-700 dark:text-gray-400">
            No stages yet. Add the first stage for this crop type.
          </p>
          <ol v-else class="space-y-2">
            <li
              v-for="(stage, index) in stages"
              :key="stage.id"
              class="rounded-md border border-gray-200 p-3 dark:border-gray-800"
            >
              <div class="flex flex-wrap items-start justify-between gap-2">
                <div class="min-w-0">
                  <p class="text-sm font-semibold text-gray-900 dark:text-gray-100">
                    {{ index + 1 }}. {{ stage.name }}
                  </p>
                  <p v-if="stage.descr" class="text-xs text-gray-500 dark:text-gray-400">
                    {{ stage.descr }}
                  </p>
                  <p class="mt-1 text-xs text-gray-500 dark:text-gray-400">
                    <span v-if="stage.duration_days != null">Auto-advances after {{ stage.duration_days }} day{{ stage.duration_days === 1 ? '' : 's' }}</span>
                    <span v-else>Manual advance only</span>
                    <span v-if="stage.target_temperature != null"> · {{ stage.target_temperature }} °C</span>
                    <span v-if="stage.target_humidity != null"> · {{ stage.target_humidity }} %</span>
                  </p>
                </div>
                <div class="flex flex-wrap items-center gap-2 text-xs">
                  <button
                    type="button"
                    class="rounded border border-gray-300 px-1.5 py-0.5 text-gray-600 hover:bg-gray-50 disabled:opacity-40 dark:border-gray-700 dark:text-gray-300 dark:hover:bg-gray-800"
                    :disabled="index === 0"
                    aria-label="Move stage up"
                    @click="moveStage(index, -1)"
                  >
                    ↑
                  </button>
                  <button
                    type="button"
                    class="rounded border border-gray-300 px-1.5 py-0.5 text-gray-600 hover:bg-gray-50 disabled:opacity-40 dark:border-gray-700 dark:text-gray-300 dark:hover:bg-gray-800"
                    :disabled="index === stages.length - 1"
                    aria-label="Move stage down"
                    @click="moveStage(index, 1)"
                  >
                    ↓
                  </button>
                  <button type="button" class="font-medium text-emerald-700 hover:underline dark:text-emerald-400" @click="startEditStage(stage)">
                    Edit
                  </button>
                  <button
                    type="button"
                    class="font-medium text-emerald-700 hover:underline dark:text-emerald-400"
                    @click="toggleSchedule(stage)"
                  >
                    {{ scheduleStageId === stage.id ? 'Hide schedule' : 'Schedule' }}
                  </button>
                  <template v-if="confirmDeleteStageId === stage.id">
                    <span class="text-gray-500 dark:text-gray-400">Delete?</span>
                    <button
                      type="button"
                      class="rounded bg-red-600 px-2 py-0.5 font-medium text-white hover:bg-red-700 disabled:opacity-60"
                      :disabled="deletingStageId === stage.id"
                      @click="confirmDeleteStage(stage)"
                    >
                      {{ deletingStageId === stage.id ? 'Deleting…' : 'Confirm' }}
                    </button>
                    <button type="button" class="text-gray-600 hover:underline dark:text-gray-300" @click="confirmDeleteStageId = null">
                      Cancel
                    </button>
                  </template>
                  <button
                    v-else
                    type="button"
                    class="font-medium text-red-600 hover:underline dark:text-red-400"
                    @click="confirmDeleteStageId = stage.id"
                  >
                    Delete
                  </button>
                </div>
              </div>
            </li>
          </ol>

          <div
            v-if="scheduleStage"
            class="rounded-md border border-gray-200 p-3 dark:border-gray-800"
          >
            <h3 class="mb-2 text-sm font-semibold text-gray-900 dark:text-gray-100">
              {{ scheduleStage.name }} schedule
            </h3>
            <ScheduleEditor
              :key="scheduleStage.id"
              :stage-id="scheduleStage.id"
              @saved="onScheduleSaved"
            />
          </div>
        </template>
      </section>
    </div>
  </div>
</template>
