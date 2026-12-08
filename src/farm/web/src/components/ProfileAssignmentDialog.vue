<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import type { EnvironmentProfilePublic } from '@/api/types.gen';

const props = defineProps<{
  open: boolean;
  profiles: EnvironmentProfilePublic[];
  currentProfileId: number | null;
  saving: boolean;
  error: string | null;
}>();

const emit = defineEmits<{ close: []; apply: [profileId: number | null] }>();

const selectedProfileId = ref<number | null>(props.currentProfileId);

const changed = computed(() => selectedProfileId.value !== props.currentProfileId);

watch(
  () => props.open,
  (open) => {
    if (open) selectedProfileId.value = props.currentProfileId;
  },
);
</script>

<template>
  <div
    v-if="open"
    class="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
    role="dialog"
    aria-modal="true"
    aria-labelledby="assign-profile-dialog-title"
    @click.self="emit('close')"
  >
    <div class="w-full max-w-sm rounded-lg bg-white p-4 shadow-xl dark:bg-gray-900">
      <h3 id="assign-profile-dialog-title" class="text-base font-semibold text-gray-900 dark:text-gray-100">
        Change profile
      </h3>
      <label for="profile-select" class="mt-3 block text-sm font-medium text-gray-700 dark:text-gray-200">
        Profile
        <select
          id="profile-select"
          v-model="selectedProfileId"
          class="mt-1 block w-full rounded-md border border-gray-300 bg-white px-2 py-1 text-sm dark:border-gray-700 dark:bg-gray-800"
        >
          <option :value="null">Unmanaged</option>
          <option v-for="profile in profiles" :key="profile.id" :value="profile.id">
            {{ profile.name }}
          </option>
        </select>
      </label>
      <p v-if="error" class="mt-3 text-sm text-red-700 dark:text-red-300">{{ error }}</p>
      <div class="mt-4 flex items-center justify-end gap-2">
        <button
          type="button"
          class="text-sm font-medium text-gray-600 hover:underline dark:text-gray-300"
          @click="emit('close')"
        >
          Cancel
        </button>
        <button
          type="button"
          class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
          :disabled="!changed || saving"
          @click="emit('apply', selectedProfileId)"
        >
          {{ saving ? 'Assigning…' : 'Apply' }}
        </button>
      </div>
    </div>
  </div>
</template>
