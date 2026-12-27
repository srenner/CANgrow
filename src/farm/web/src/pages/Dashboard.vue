<script setup lang="ts">
import { computed } from 'vue';
import type { CropPublic, CropStageHistoryPublic } from '@/api/types.gen';
import CropCard from '@/components/CropCard.vue';
import NodeDiagram from '@/components/dashboard/NodeDiagram.vue';
import { useDashboardData } from '@/composables/useDashboardData';
import { useServiceStatus } from '@/composables/useServiceStatus';

defineOptions({ name: 'Dashboard' });

const { status: serviceStatus, error: serviceStatusError } = useServiceStatus();

const {
  environments,
  crops,
  cropTypes,
  cropStageHistories,
  plants,
  nodes,
  environmentContents,
  environmentError,
  liveError,
  actionBusy,
  actionError,
  placePlant,
  createEnvironment,
} = useDashboardData();

const activeCrops = computed(() => crops.value.filter((crop) => crop.is_active));
const environmentNames = computed(
  () => new Map(environments.value.map((environment) => [environment.id, environment.name])),
);
const cropTypeNames = computed(
  () => new Map(cropTypes.value.map((cropType) => [cropType.id, cropType.name])),
);
const plantCountByCrop = computed(() => {
  const counts = new Map<number, number>();
  for (const plant of plants.value) {
    if (!plant.is_active || plant.crop_id == null) continue;
    counts.set(plant.crop_id, (counts.get(plant.crop_id) ?? 0) + 1);
  }
  return counts;
});

function cropTypeName(crop: CropPublic): string {
  if (crop.crop_type_id == null) return 'No type';
  return cropTypeNames.value.get(crop.crop_type_id) ?? 'Unknown type';
}

function currentStageFor(cropId: number): CropStageHistoryPublic | null {
  const entries = cropStageHistories.value[cropId] ?? [];
  return [...entries].reverse().find((entry) => entry.left_at == null) ?? null;
}

function environmentName(crop: CropPublic): string | null {
  if (crop.environment_id == null) return null;
  return environmentNames.value.get(crop.environment_id) ?? null;
}
</script>

<template>
  <div class="mx-auto w-full max-w-5xl space-y-4 px-4 py-6">
    <p v-if="environmentError" class="text-xs text-red-700 dark:text-red-300">
      {{ environmentError }}
    </p>
    <p v-if="liveError" class="text-xs text-amber-700 dark:text-amber-400">
      {{ liveError }}
    </p>

    <section
      v-if="activeCrops.length"
      aria-labelledby="active-crops-heading"
      class="space-y-3"
    >
      <h2
        id="active-crops-heading"
        class="text-sm font-semibold tracking-wide text-gray-600 uppercase dark:text-gray-300"
      >
        Active crops
      </h2>
      <div class="space-y-3">
        <CropCard
          v-for="crop in activeCrops"
          :key="crop.id"
          :crop="crop"
          :type-name="cropTypeName(crop)"
          :environment-name="environmentName(crop)"
          :current-stage-name="currentStageFor(crop.id)?.stage_name"
          :plant-count="plantCountByCrop.get(crop.id) ?? 0"
        />
      </div>
    </section>

    <NodeDiagram
      :nodes="nodes"
      :environments="environments"
      :plants="plants"
      :environment-contents="environmentContents"
      :service-status="serviceStatus"
      :service-status-error="serviceStatusError"
      :busy="actionBusy"
      :action-error="actionError"
      @place-plant="placePlant"
      @create-environment="createEnvironment"
    />
  </div>
</template>

<style scoped></style>
