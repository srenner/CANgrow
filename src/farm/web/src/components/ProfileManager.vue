<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import type { EnvironmentProfilePublic } from '@/api/types.gen';
import { EnvironmentProfile as EnvironmentProfileService } from '@/api/sdk.gen';
import { apiErrorMessage } from '@/util/apiError';
import ScheduleEditor from '@/components/ScheduleEditor.vue';

const props = defineProps<{ open: boolean }>();
const emit = defineEmits<{ close: []; changed: [] }>();

interface Draft {
  name: string;
  descr: string;
}

const profiles = ref<EnvironmentProfilePublic[]>([]);
const loading = ref(false);
const saving = ref(false);
const deletingId = ref<number | null>(null);
const confirmDeleteId = ref<number | null>(null);
const error = ref<string | null>(null);

const formOpen = ref(false);
const editingId = ref<number | null>(null);
const draft = ref<Draft>(blankDraft());

function blankDraft(): Draft {
  return {
    name: '',
    descr: '',
  };
}

const sortedProfiles = computed(() =>
  [...profiles.value].sort((a, b) => a.name.localeCompare(b.name)),
);

async function loadProfiles(): Promise<void> {
  loading.value = true;
  error.value = null;
  try {
    const { data, error: requestError } = await EnvironmentProfileService.listEnvironmentProfiles();
    if (requestError) throw requestError;
    profiles.value = data ?? [];
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to load profiles.');
  } finally {
    loading.value = false;
  }
}

function startCreate(): void {
  editingId.value = null;
  draft.value = blankDraft();
  formOpen.value = true;
  error.value = null;
}

function startEdit(profile: EnvironmentProfilePublic): void {
  editingId.value = profile.id;
  draft.value = {
    name: profile.name,
    descr: profile.descr ?? '',
  };
  formOpen.value = true;
  error.value = null;
}

function cancelForm(): void {
  formOpen.value = false;
  editingId.value = null;
  error.value = null;
}

async function save(): Promise<void> {
  const name = draft.value.name.trim();
  if (!name) {
    error.value = 'Profile name is required.';
    return;
  }

  saving.value = true;
  error.value = null;

  const body = {
    name,
    descr: draft.value.descr.trim(),
  };

  try {
    const creating = editingId.value == null;
    const result = creating
      ? await EnvironmentProfileService.createEnvironmentProfile({ body })
      : await EnvironmentProfileService.updateEnvironmentProfile({
          path: { id: editingId.value as number },
          body,
        });

    if (result.error) throw result.error;

    if (creating) {
      if (result.data) {
        editingId.value = result.data.id;
      } else {
        formOpen.value = false;
      }
    }

    await loadProfiles();
    emit('changed');
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to save the profile.');
  } finally {
    saving.value = false;
  }
}

async function onScheduleSaved(): Promise<void> {
  await loadProfiles();
  emit('changed');
}

function askDelete(profile: EnvironmentProfilePublic): void {
  confirmDeleteId.value = profile.id;
  error.value = null;
}

async function confirmDelete(profile: EnvironmentProfilePublic): Promise<void> {
  deletingId.value = profile.id;
  error.value = null;

  try {
    const { error: requestError } = await EnvironmentProfileService.deleteEnvironmentProfile({
      path: { id: profile.id },
    });
    if (requestError) throw requestError;

    if (editingId.value === profile.id) cancelForm();
    confirmDeleteId.value = null;
    await loadProfiles();
    emit('changed');
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to delete the profile.');
  } finally {
    deletingId.value = null;
  }
}

watch(
  () => props.open,
  (open) => {
    if (!open) return;
    formOpen.value = false;
    editingId.value = null;
    confirmDeleteId.value = null;
    error.value = null;
    void loadProfiles();
  },
  { immediate: true },
);
</script>

<template>
  <div
    v-if="open"
    class="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
    role="dialog"
    aria-modal="true"
    aria-labelledby="profiles-dialog-title"
    @click.self="emit('close')"
  >
    <div class="flex max-h-[90vh] w-full max-w-2xl flex-col rounded-lg bg-white shadow-xl dark:bg-gray-900">
      <div class="flex items-center justify-between gap-3 border-b border-gray-200 p-4 dark:border-gray-800">
        <div>
          <h2 id="profiles-dialog-title" class="text-lg font-semibold text-gray-900 dark:text-gray-100">
            Profiles
          </h2>
          <p class="mt-1 text-xs text-gray-500 dark:text-gray-400">
            Reusable environment settings. Assign a profile from an environment page.
          </p>
        </div>
        <button
          type="button"
          class="rounded p-1 text-gray-500 hover:bg-gray-100 dark:text-gray-400 dark:hover:bg-gray-800"
          aria-label="Close"
          @click="emit('close')"
        >
          ✕
        </button>
      </div>

      <div class="min-h-0 flex-1 overflow-y-auto p-4">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <button
            type="button"
            class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700"
            @click="startCreate"
          >
            New profile
          </button>
          <span v-if="loading" class="text-xs text-gray-500 dark:text-gray-400">Loading…</span>
        </div>

        <p v-if="error" class="mt-3 text-sm text-red-700 dark:text-red-300">{{ error }}</p>

        <div v-if="formOpen" class="mt-4 rounded-md border border-gray-200 p-3 dark:border-gray-800">
          <h3 class="text-sm font-semibold text-gray-900 dark:text-gray-100">
            {{ editingId == null ? 'New profile' : 'Edit profile' }}
          </h3>

          <div class="mt-3 grid gap-3 sm:grid-cols-2">
            <label class="text-sm font-medium text-gray-700 dark:text-gray-200 sm:col-span-2">
              Name
              <input
                v-model="draft.name"
                type="text"
                required
                class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
              />
            </label>
            <label class="text-sm font-medium text-gray-700 dark:text-gray-200 sm:col-span-2">
              Description
              <input
                v-model="draft.descr"
                type="text"
                class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
              />
            </label>
          </div>

          <div class="mt-3 flex items-center gap-2">
            <button
              type="button"
              class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
              :disabled="saving"
              @click="save"
            >
              {{ saving ? 'Saving…' : 'Save' }}
            </button>
            <button
              type="button"
              class="text-sm font-medium text-gray-600 hover:underline dark:text-gray-300"
              @click="cancelForm"
            >
              Cancel
            </button>
          </div>

          <div v-if="editingId != null" class="mt-4">
            <ScheduleEditor :key="editingId" :profile-id="editingId" @saved="onScheduleSaved" />
          </div>
        </div>

        <p v-if="!loading && !sortedProfiles.length" class="mt-4 text-sm text-gray-500 dark:text-gray-400">
          No profiles yet.
        </p>

        <ul v-else class="mt-4 divide-y divide-gray-200 dark:divide-gray-800">
          <li
            v-for="profile in sortedProfiles"
            :key="profile.id"
            class="flex flex-wrap items-center justify-between gap-3 py-3"
          >
            <div class="min-w-0">
              <p class="truncate text-sm font-semibold text-gray-900 dark:text-gray-100">
                {{ profile.name }}
              </p>
              <p v-if="profile.descr" class="truncate text-xs text-gray-500 dark:text-gray-400">
                {{ profile.descr }}
              </p>
              <p class="mt-1 text-xs text-gray-500 dark:text-gray-400">
                <span v-if="profile.target_temperature != null">{{ profile.target_temperature }} °C</span>
                <span v-if="profile.target_humidity != null"> · {{ profile.target_humidity }} %</span>
              </p>
            </div>

            <div class="flex shrink-0 items-center gap-2">
              <template v-if="confirmDeleteId === profile.id">
                <span class="text-xs text-gray-500 dark:text-gray-400">Delete?</span>
                <button
                  type="button"
                  class="rounded bg-red-600 px-2 py-1 text-xs font-medium text-white hover:bg-red-700 disabled:opacity-60"
                  :disabled="deletingId === profile.id"
                  @click="confirmDelete(profile)"
                >
                  {{ deletingId === profile.id ? 'Deleting…' : 'Confirm' }}
                </button>
                <button
                  type="button"
                  class="text-xs font-medium text-gray-600 hover:underline dark:text-gray-300"
                  @click="confirmDeleteId = null"
                >
                  Cancel
                </button>
              </template>
              <template v-else>
                <button
                  type="button"
                  class="text-sm font-medium text-emerald-700 hover:underline dark:text-emerald-400"
                  @click="startEdit(profile)"
                >
                  Edit
                </button>
                <button
                  type="button"
                  class="text-sm font-medium text-red-600 hover:underline dark:text-red-400"
                  @click="askDelete(profile)"
                >
                  Delete
                </button>
              </template>
            </div>
          </li>
        </ul>
      </div>
    </div>
  </div>
</template>
