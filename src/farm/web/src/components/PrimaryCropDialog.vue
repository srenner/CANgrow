<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import type { CropPublic } from '@/api/types.gen';

const props = defineProps<{
  open: boolean;
  crops: CropPublic[];
  currentCropId: number | null;
  saving: boolean;
  error: string | null;
}>();

const emit = defineEmits<{ close: []; apply: [cropId: number | null] }>();

const selectedCropId = ref<number | null>(props.currentCropId);

const changed = computed(() => selectedCropId.value !== props.currentCropId);

watch(
  () => props.open,
  (open) => {
    if (open) selectedCropId.value = props.currentCropId;
  },
);
</script>

<template>
  <div
    v-if="open"
    class="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
    role="dialog"
    aria-modal="true"
    aria-labelledby="assign-primary-crop-dialog-title"
    @click.self="emit('close')"
  >
    <div class="w-full max-w-sm rounded-lg bg-white p-4 shadow-xl dark:bg-gray-900">
      <h3 id="assign-primary-crop-dialog-title" class="text-base font-semibold text-gray-900 dark:text-gray-100">
        Change primary crop
      </h3>
      <p class="mt-1 text-xs text-gray-500 dark:text-gray-400">
        The primary crop's current stage drives this environment's targets.
      </p>
      <label for="primary-crop-select" class="mt-3 block text-sm font-medium text-gray-700 dark:text-gray-200">
        Primary crop
        <select
          id="primary-crop-select"
          v-model="selectedCropId"
          class="mt-1 block w-full rounded-md border border-gray-300 bg-white px-2 py-1 text-sm dark:border-gray-700 dark:bg-gray-800"
        >
          <option :value="null">Unmanaged</option>
          <option v-for="crop in crops" :key="crop.id" :value="crop.id">
            {{ crop.name }}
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
          @click="emit('apply', selectedCropId)"
        >
          {{ saving ? 'Assigning…' : 'Apply' }}
        </button>
      </div>
    </div>
  </div>
</template>
