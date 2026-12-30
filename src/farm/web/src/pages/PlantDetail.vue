<script setup lang="ts">
import { computed, nextTick, ref } from 'vue';
import { RouterLink, useRoute } from 'vue-router';
import { CheckIcon, PencilIcon, XMarkIcon } from '@heroicons/vue/24/outline';
import NodeStatus from '@/components/widgets/kinds/node/Status.vue';
import NodeBody from '@/components/widgets/kinds/node/Body.vue';
import PlantLiveSensorsStatus from '@/components/widgets/kinds/plant-live-sensors/Status.vue';
import PlantLiveSensorsBody from '@/components/widgets/kinds/plant-live-sensors/Body.vue';
import PlantHistoryStatus from '@/components/widgets/kinds/plant-history/Status.vue';
import PlantHistoryBody from '@/components/widgets/kinds/plant-history/Body.vue';
import PlantSummaryStatus from '@/components/widgets/kinds/plant-summary/Status.vue';
import PlantSummaryBody from '@/components/widgets/kinds/plant-summary/Body.vue';
import PlantWidgetIcon from '@/components/widgets/icons/PlantWidgetIcon.vue';
import { PLANT_WIDGETS } from '@/components/widgets/registries/plant';
import EntityIcon from '@/components/ui/EntityIcon.vue';
import PageTitle from '@/components/ui/PageTitle.vue';
import DataRateBadge from '@/components/widgets/DataRateBadge.vue';
import WidgetBoard from '@/components/widgets/WidgetBoard.vue';
import { useDashboardLive, type DashboardTopic } from '@/composables/useDashboardLive';
import { useEnvironmentSchedule } from '@/composables/useEnvironmentSchedule';
import { usePlantHistoryData } from '@/composables/usePlantHistoryData';
import { usePlantLiveCharts } from '@/composables/usePlantLiveCharts';
import { usePlantPage } from '@/composables/usePlantPage';
import { apiErrorMessage } from '@/util/apiError';
import { API_HTTP_BASE } from '@/util/apiBase';
import { canBusUnavailableMessage } from '@/util/canBus';

const route = useRoute();
const id = computed(() => Number.parseInt(route.params.id as string, 10));
const scopeKey = computed(() => `cangrow.plant.v1:${id.value}`);

const {
  plant,
  node,
  crop,
  environment,
  environmentId,
  configuredSoilMoistureRange,
  loading,
  error,
  reload,
} = usePlantPage(id);

const history = usePlantHistoryData(
  id,
  computed(() => plant.value?.crop_id ?? null),
);

const schedule = useEnvironmentSchedule(environmentId);

function expectedRange(
  target: number | null | undefined,
  tolerance: number | null | undefined,
): { min: number; max: number } | null {
  if (target == null || tolerance == null) return null;
  return { min: target - tolerance, max: target + tolerance };
}

const environmentTemperatureRange = computed(() =>
  expectedRange(
    schedule.activeTargets.value?.target_temperature,
    schedule.activeTargets.value?.temperature_tolerance,
  ),
);
const environmentHumidityRange = computed(() =>
  expectedRange(
    schedule.activeTargets.value?.target_humidity,
    schedule.activeTargets.value?.humidity_tolerance,
  ),
);

const charts = usePlantLiveCharts(id, environmentId, schedule.activeTargets);

const liveTopics = computed<DashboardTopic[]>(() =>
  node.value ? ['system-status', 'can-node-stats', 'can-frames'] : [],
);
const {
  canNodeStats,
  canFrames,
  systemStatus,
  errors: liveErrors,
} = useDashboardLive(liveTopics);
const canUnavailable = computed(() =>
  canBusUnavailableMessage(systemStatus.value, liveErrors.value['system-status'] ?? null),
);
const canStatsError = computed(() => liveErrors.value['can-node-stats'] ?? null);
const nodeStats = computed(() =>
  node.value ? (canNodeStats.value.get(node.value.id) ?? null) : null,
);
const nodeEnvironments = computed(() => (environment.value ? [environment.value] : []));
const plantLocation = computed(() => {
  if (!plant.value) return 'Unplaced';
  if (plant.value.crop_id != null) {
    return crop.value?.name ? `Crop: ${crop.value.name}` : 'In a crop';
  }
  if (plant.value.environment_id != null) {
    return environment.value?.name ? `Environment: ${environment.value.name}` : 'In an environment';
  }
  return 'Unplaced';
});

const moistureAxisRange = computed<[number, number]>(() => {
  if (configuredSoilMoistureRange.value) return configuredSoilMoistureRange.value;
  let min = Infinity;
  let max = -Infinity;
  for (const reading of charts.plantLive.items.value) {
    if (reading.soil_moisture == null) continue;
    min = Math.min(min, reading.soil_moisture);
    max = Math.max(max, reading.soil_moisture);
  }
  if (!Number.isFinite(min) || !Number.isFinite(max)) return [200, 2000];
  const mid = (min + max) / 2;
  const halfSpan = Math.max((max - min) * 0.7, 100);
  return [mid - halfSpan, mid + halfSpan];
});

const latestReading = computed(
  () => charts.latestPlantReading.value ?? history.latestFromHistory.value,
);

const editingName = ref(false);
const nameInput = ref('');
const savingName = ref(false);
const renameError = ref<string | null>(null);
const nameInputEl = ref<HTMLInputElement | null>(null);

function startRename(): void {
  if (!plant.value) return;
  nameInput.value = plant.value.name;
  renameError.value = null;
  editingName.value = true;
  void nextTick(() => {
    nameInputEl.value?.focus();
    nameInputEl.value?.select();
  });
}

function cancelRename(): void {
  editingName.value = false;
  renameError.value = null;
}

async function saveRename(): Promise<void> {
  if (!plant.value || savingName.value) return;
  const name = nameInput.value.trim();
  if (!name) {
    renameError.value = 'Plant name is required.';
    return;
  }
  savingName.value = true;
  renameError.value = null;
  try {
    const response = await fetch(`${API_HTTP_BASE}/plant/${plant.value.id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name }),
    });
    if (!response.ok) throw new Error(`Request failed (${response.status})`);
    const data = (await response.json()) as typeof plant.value;
    plant.value = data ?? { ...plant.value, name };
    editingName.value = false;
  } catch (err) {
    renameError.value = apiErrorMessage(err, 'Unable to rename the plant.');
  } finally {
    savingName.value = false;
  }
}

</script>

<template>
  <div class="mx-auto w-full max-w-5xl space-y-4 px-4 py-6">
    <PageTitle>
      <template #leading>
        <EntityIcon kind="plant" />
      </template>
      <template #default>
        <form
          v-if="editingName"
          class="flex min-w-0 items-center gap-1"
          @submit.prevent="saveRename"
        >
          <input
            ref="nameInputEl"
            v-model="nameInput"
            type="text"
            aria-label="Plant name"
            :disabled="savingName"
            class="min-w-0 rounded-md border border-gray-300 bg-white px-2 py-1 text-base font-semibold text-gray-900 focus:border-emerald-500 focus:outline-none disabled:opacity-60 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-100"
            @keydown.esc.prevent="cancelRename"
          />
          <button
            type="submit"
            class="btn btn-ghost btn-xs btn-square text-emerald-700 dark:text-emerald-400"
            title="Save name"
            aria-label="Save name"
            :disabled="savingName"
          >
            <CheckIcon class="size-4" />
          </button>
          <button
            type="button"
            class="btn btn-ghost btn-xs btn-square text-gray-600 dark:text-gray-300"
            title="Cancel rename"
            aria-label="Cancel rename"
            :disabled="savingName"
            @click="cancelRename"
          >
            <XMarkIcon class="size-4" />
          </button>
        </form>
        <template v-else>
          <span>{{ plant?.name ?? 'Plant' }}</span>
          <button
            v-if="plant"
            type="button"
            class="btn btn-ghost btn-xs btn-square text-gray-500 dark:text-gray-400"
            title="Rename plant"
            aria-label="Rename plant"
            @click="startRename"
          >
            <PencilIcon class="size-4" />
          </button>
        </template>
      </template>
      <template #meta>
        <span v-if="plant?.species" class="text-sm font-normal text-gray-500 dark:text-gray-400">
          {{ plant.species }}
        </span>
      </template>
      <template #actions>
        <RouterLink
          v-if="!environment && crop"
          :to="`/crop/${crop.id}`"
          class="font-medium text-emerald-700 hover:underline dark:text-emerald-400"
        >
          {{ crop.name ?? `Crop ${crop.id}` }}
        </RouterLink>
        <DataRateBadge />
      </template>
    </PageTitle>

    <p v-if="renameError" class="text-sm text-red-700 dark:text-red-300">{{ renameError }}</p>
    <div v-if="loading">Loading...</div>
    <div v-else-if="error">{{ error }}</div>
    <template v-else>
      <WidgetBoard
        :widgets="PLANT_WIDGETS"
        :scope-key="scopeKey"
        :reconcile-ready="!!plant"
      >
        <template #icon="{ widget }">
          <PlantWidgetIcon :kind="widget.kind" />
        </template>
        <template #status="{ widget }">
          <PlantSummaryStatus
            v-if="widget.kind === 'plant-summary'"
            :reading="latestReading"
            :environment="environment"
            :environment-temperature="charts.latestEnvironmentTemperature.value"
            :environment-humidity="charts.latestEnvironmentHumidity.value"
          />
          <PlantLiveSensorsStatus
            v-else-if="widget.kind === 'live-sensors'"
            :latest-environment-temperature="charts.latestEnvironmentTemperature.value"
            :latest-soil-temperature="latestReading?.soil_temperature ?? null"
            :latest-environment-humidity="charts.latestEnvironmentHumidity.value"
            :latest-soil-moisture="latestReading?.soil_moisture ?? null"
          />
          <template v-else-if="widget.kind === 'node'">
            <NodeStatus
              v-if="node"
              :node="node"
              :stats="nodeStats"
              :stats-error="canStatsError"
              :can-unavailable="canUnavailable"
            />
            <span v-else class="text-xs text-gray-500 dark:text-gray-400">No node linked</span>
          </template>
          <PlantHistoryStatus
            v-else
            :count="history.records.value.length"
            :stage-count="history.stageSummaries.value.length"
          />
        </template>

        <template #default="{ widget }">
          <PlantSummaryBody
            v-if="widget.kind === 'plant-summary'"
            :plant="plant"
            :reading="latestReading"
            :environment="environment"
            :node="node"
            :environment-temperature="charts.latestEnvironmentTemperature.value"
            :environment-humidity="charts.latestEnvironmentHumidity.value"
            :environment-temperature-range="environmentTemperatureRange"
            :environment-humidity-range="environmentHumidityRange"
          />
          <PlantLiveSensorsBody
            v-else-if="widget.kind === 'live-sensors'"
            :temperature-chart-data="charts.temperatureChartData.value"
            :temperature-series="charts.temperatureChartSeries"
            :temperature-bands="charts.temperatureRelayBands.value"
            :temperature-value-bands="charts.temperatureValueBands.value"
            :moisture-chart-data="charts.moistureChartData.value"
            :moisture-series="charts.moistureChartSeries"
            :moisture-value-bands="charts.moistureValueBands.value"
            :moisture-axis-ranges="{ right: moistureAxisRange }"
            :x-range="charts.xRange.value"
          />
          <template v-else-if="widget.kind === 'node'">
            <NodeBody
              v-if="node"
              :node="node"
              :linked-plant="plant"
              :linked-environment="environment"
              :plant-location="plantLocation"
              :environments="nodeEnvironments"
              :plant-sort-order="0"
              :environment-sort-order="1"
              :frames="canFrames"
              :stats="nodeStats"
              :stats-error="canStatsError"
              :can-unavailable="canUnavailable"
              @changed="reload"
            />
            <p v-else class="pt-3 text-sm text-gray-500 dark:text-gray-400">
              No node linked to this plant.
            </p>
          </template>
          <PlantHistoryBody
            v-else
            :records="history.recordsNewestFirst.value"
            :stages="history.stageSummaries.value"
          />
        </template>
      </WidgetBoard>
    </template>
  </div>
</template>

<style scoped></style>
