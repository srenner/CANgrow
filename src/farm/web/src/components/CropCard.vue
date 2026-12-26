<script setup lang="ts">
import { RouterLink } from 'vue-router';
import type { CropPublic } from '@/api/types.gen';
import { formatDate } from '@/util/dates';

defineProps<{
  crop: CropPublic;
  typeName: string;
  environmentName?: string | null;
  currentStageName?: string | null;
  plantCount: number;
}>();
</script>

<template>
  <article
    class="flex flex-col gap-3 rounded-lg border border-gray-200 bg-white p-4 shadow-sm dark:border-gray-800 dark:bg-gray-900 sm:flex-row sm:items-center sm:justify-between"
  >
    <div class="min-w-0">
      <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
        <h2 class="text-lg font-semibold text-gray-900 dark:text-gray-100">
          {{ typeName }}
        </h2>
        <span v-if="crop.name" class="text-sm text-gray-500 dark:text-gray-400">
          {{ crop.name }}
        </span>
        <span
          v-if="currentStageName"
          class="inline-flex items-center rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300"
        >
          {{ currentStageName }}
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
        <span v-if="environmentName">{{ environmentName }}</span>
        <span v-else>Unplaced</span>
        <span> · {{ plantCount }} {{ plantCount === 1 ? 'plant' : 'plants' }}</span>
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
</template>

<style scoped></style>
