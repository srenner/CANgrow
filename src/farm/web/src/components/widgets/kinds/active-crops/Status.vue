<script setup lang="ts">
import { computed } from 'vue';
import StatusChip from '@/components/widgets/StatusChip.vue';
import WidgetStatusBar from '@/components/widgets/WidgetStatusBar.vue';
import { useDashboardLive } from '@/composables/useDashboardLive';

defineOptions({ name: 'ActiveCropsStatus' });

const { crops, plants, environments, errors } = useDashboardLive([
  'crops',
  'plants',
  'environments',
]);

const loading = computed(() => crops.value === null);
const activeCrops = computed(
  () => (crops.value ?? []).filter((crop) => crop.is_active),
);
const activeCropIds = computed(
  () => new Set(activeCrops.value.map((crop) => crop.id)),
);
const cropPlantCount = computed(
  () =>
    (plants.value ?? []).filter(
      (plant) =>
        plant.is_active &&
        plant.crop_id != null &&
        activeCropIds.value.has(plant.crop_id),
    ).length,
);
const placedCount = computed(
  () =>
    activeCrops.value.filter(
      (crop) =>
        crop.environment_id != null &&
        (environments.value ?? []).some(
          (environment) =>
            environment.id === crop.environment_id && environment.is_active,
        ),
    ).length,
);
const liveError = computed(
  () => errors.value.crops ?? errors.value.plants ?? errors.value.environments ?? null,
);
</script>

<template>
  <WidgetStatusBar>
    <StatusChip v-if="loading">Loading crops…</StatusChip>
    <template v-else>
      <StatusChip :tone="activeCrops.length ? 'success' : 'neutral'">
        {{ activeCrops.length }} active {{ activeCrops.length === 1 ? 'crop' : 'crops' }}
      </StatusChip>
      <StatusChip v-if="activeCrops.length">
        {{ cropPlantCount }} {{ cropPlantCount === 1 ? 'plant' : 'plants' }}
      </StatusChip>
      <StatusChip v-if="activeCrops.length">
        {{ placedCount }} placed
      </StatusChip>
    </template>
    <StatusChip v-if="liveError" tone="warning">{{ liveError }}</StatusChip>
  </WidgetStatusBar>
</template>
