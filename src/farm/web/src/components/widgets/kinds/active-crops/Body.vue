<script setup lang="ts">
import { computed } from 'vue';
import { RouterLink } from 'vue-router';
import type { CropPublic } from '@/api/types.gen';
import { useCropCurrentStages } from '@/composables/useCropCurrentStages';
import { useDashboardLive } from '@/composables/useDashboardLive';
import { formatDate } from '@/util/dates';

defineOptions({ name: 'ActiveCropsBody' });

const { crops, plants, environments, errors } = useDashboardLive([
  'crops',
  'plants',
  'environments',
]);

const activeCrops = computed(() =>
  (crops.value ?? [])
    .filter((crop) => crop.is_active)
    .sort((a, b) => cropName(a).localeCompare(cropName(b)) || a.id - b.id),
);
const environmentNames = computed(
  () =>
    new Map(
      (environments.value ?? [])
        .filter((environment) => environment.is_active)
        .map((environment) => [environment.id, environment.name]),
    ),
);
const plantCountByCrop = computed(() => {
  const counts = new Map<number, number>();
  for (const plant of plants.value ?? []) {
    if (!plant.is_active || plant.crop_id == null) continue;
    counts.set(plant.crop_id, (counts.get(plant.crop_id) ?? 0) + 1);
  }
  return counts;
});
const {
  currentStageByCrop,
  loaded: stagesLoaded,
  error: stagesError,
} = useCropCurrentStages(() => activeCrops.value.map((crop) => crop.id));
const fullError = computed(
  () =>
    errors.value.crops ??
    errors.value.plants ??
    errors.value.environments ??
    stagesError.value ??
    null,
);

function cropName(crop: CropPublic): string {
  return crop.name?.trim() || `Crop ${crop.id}`;
}

function environmentFor(crop: CropPublic): { id: number; name: string } | null {
  if (crop.environment_id == null) return null;
  return {
    id: crop.environment_id,
    name: environmentNames.value.get(crop.environment_id) ?? `Environment ${crop.environment_id}`,
  };
}
</script>

<template>
  <div class="space-y-3 pt-4">
    <p v-if="fullError" class="text-xs text-amber-700 dark:text-amber-400">
      {{ fullError }}
    </p>
    <p
      v-if="crops === null"
      class="rounded-lg border border-gray-200 bg-gray-50 px-4 py-6 text-sm text-gray-500 dark:border-gray-800 dark:bg-gray-800/40 dark:text-gray-400"
    >
      Loading crops…
    </p>
    <div
      v-else-if="!activeCrops.length"
      class="rounded-lg border border-dashed border-gray-300 bg-gray-50 px-4 py-8 text-center dark:border-gray-700 dark:bg-gray-800/40"
    >
      <p class="text-sm font-medium text-gray-900 dark:text-gray-100">No active crops.</p>
      <p class="mt-1 text-xs text-gray-500 dark:text-gray-400">
        Add a crop on the Crops page to see it here.
      </p>
    </div>
    <ul v-else class="grid gap-3 sm:grid-cols-2">
      <li
        v-for="crop in activeCrops"
        :key="crop.id"
        class="flex min-w-0 flex-col gap-2 rounded-lg border border-gray-200 bg-gray-50 p-3 dark:border-gray-800 dark:bg-gray-800/40"
      >
        <div class="flex min-w-0 items-start justify-between gap-2">
          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
              <h4 class="truncate text-sm font-semibold text-gray-900 dark:text-gray-100">
                {{ cropName(crop) }}
              </h4>
              <span
                v-if="currentStageByCrop.get(crop.id)"
                class="inline-flex items-center rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300"
              >
                {{ currentStageByCrop.get(crop.id) }}
              </span>
              <span
                v-else-if="stagesLoaded"
                class="inline-flex items-center rounded-full bg-gray-100 px-2 py-0.5 text-[11px] font-medium text-gray-600 dark:bg-gray-800 dark:text-gray-300"
              >
                No stage
              </span>
            </div>
            <p class="mt-1 flex flex-wrap items-center gap-x-1.5 gap-y-0.5 text-xs text-gray-500 dark:text-gray-400">
              <RouterLink
                v-if="environmentFor(crop)"
                :to="`/environment/${crop.environment_id}`"
                class="font-medium text-emerald-700 hover:underline dark:text-emerald-400"
              >
                {{ environmentFor(crop)?.name }}
              </RouterLink>
              <span v-else class="italic">Unplaced</span>
              <span aria-hidden="true">·</span>
              <span>
                {{ plantCountByCrop.get(crop.id) ?? 0 }}
                {{ (plantCountByCrop.get(crop.id) ?? 0) === 1 ? 'plant' : 'plants' }}
              </span>
            </p>
          </div>
          <RouterLink
            :to="`/crop/${crop.id}`"
            :aria-label="`View ${cropName(crop)}`"
            class="shrink-0 rounded-md border border-gray-200 bg-white px-2 py-1 text-xs font-medium text-gray-700 transition hover:border-emerald-300 hover:bg-emerald-50 hover:text-emerald-800 dark:border-gray-700 dark:bg-gray-900 dark:text-gray-200 dark:hover:border-emerald-700 dark:hover:bg-emerald-950/40 dark:hover:text-emerald-300"
          >
            Open
          </RouterLink>
        </div>
        <p
          v-if="crop.descr"
          class="line-clamp-2 text-xs text-gray-600 dark:text-gray-400"
        >
          {{ crop.descr }}
        </p>
        <p
          v-if="crop.start_date != null || crop.end_date != null"
          class="mt-auto text-[11px] text-gray-500 dark:text-gray-400"
        >
          <span v-if="crop.start_date != null">Started {{ formatDate(crop.start_date) }}</span>
          <span v-if="crop.start_date != null && crop.end_date != null"> · </span>
          <span v-if="crop.end_date != null">Harvest {{ formatDate(crop.end_date) }}</span>
        </p>
      </li>
    </ul>
  </div>
</template>
