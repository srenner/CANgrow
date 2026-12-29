<script setup lang="ts">
import { computed, nextTick, ref } from 'vue';
import { RouterLink, useRoute } from 'vue-router';
import { CheckIcon, PencilIcon, XMarkIcon } from '@heroicons/vue/24/outline';
import CanNodeIcon from '@/components/CanNodeIcon.vue';
import ChartDensitySlider from '@/components/charts/ChartDensitySlider.vue';
import LiveMoistureStatus from '@/components/plant/widgets/LiveMoistureStatus.vue';
import LiveMoistureWidget from '@/components/plant/widgets/LiveMoistureWidget.vue';
import LiveTemperatureStatus from '@/components/plant/widgets/LiveTemperatureStatus.vue';
import LiveTemperatureWidget from '@/components/plant/widgets/LiveTemperatureWidget.vue';
import PlantHistoryStatus from '@/components/plant/widgets/PlantHistoryStatus.vue';
import PlantHistoryWidget from '@/components/plant/widgets/PlantHistoryWidget.vue';
import PlantSummaryStatus from '@/components/plant/widgets/PlantSummaryStatus.vue';
import PlantSummaryWidget from '@/components/plant/widgets/PlantSummaryWidget.vue';
import PlantWidgetIcon from '@/components/plant/widgets/PlantWidgetIcon.vue';
import ReadingsByStageStatus from '@/components/plant/widgets/ReadingsByStageStatus.vue';
import ReadingsByStageWidget from '@/components/plant/widgets/ReadingsByStageWidget.vue';
import {
  LIVE_MOISTURE_WIDGET_ID,
  LIVE_TEMPERATURE_WIDGET_ID,
  PLANT_WIDGETS,
} from '@/components/plant/widgets/registry';
import DataRateBadge from '@/components/widgets/DataRateBadge.vue';
import WidgetBoard from '@/components/widgets/WidgetBoard.vue';
import type { WidgetState } from '@/composables/useWidgetLayout';
import { useDateFormatter } from '@/composables/useDateFormatter';
import { useEnvironmentSchedule } from '@/composables/useEnvironmentSchedule';
import { usePlantHistoryData } from '@/composables/usePlantHistoryData';
import { usePlantLiveCharts } from '@/composables/usePlantLiveCharts';
import { usePlantPage } from '@/composables/usePlantPage';
import { apiErrorMessage } from '@/util/apiError';
import { connectivityMeta, nodeConnectivity } from '@/util/nodes';

const API_BASE = 'http://localhost:8000';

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
} = usePlantPage(id);

const history = usePlantHistoryData(
  id,
  computed(() => plant.value?.crop_id ?? null),
);

const schedule = useEnvironmentSchedule(environmentId);

const charts = usePlantLiveCharts(id, environmentId, schedule.activeTargets);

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
const { formatDate } = useDateFormatter();

const connectivity = computed(() =>
  connectivityMeta(nodeConnectivity(node.value?.last_seen_at ?? null)),
);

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
    const response = await fetch(`${API_BASE}/plant/${plant.value.id}`, {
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

function widgetVisible(
  widgetId: string,
  stateFor: (id: string, defaultState: WidgetState) => WidgetState,
): boolean {
  return stateFor(widgetId, 'full') !== 'dismissed';
}

function showDensitySlider(
  stateFor: (id: string, defaultState: WidgetState) => WidgetState,
): boolean {
  return (
    widgetVisible(LIVE_TEMPERATURE_WIDGET_ID, stateFor) ||
    widgetVisible(LIVE_MOISTURE_WIDGET_ID, stateFor)
  );
}
</script>

<template>
  <div class="mx-auto w-full max-w-5xl space-y-4 px-4 py-6">
    <div class="flex items-center justify-end">
      <DataRateBadge />
    </div>
    <div class="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
      <h1 class="flex min-w-0 flex-wrap items-center gap-x-2">
        <CanNodeIcon
          v-if="node"
          :status="node.status"
          :last-seen-at="node.last_seen_at"
        />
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
          <span class="text-xl font-semibold text-gray-900 dark:text-gray-100">
            {{ plant?.name ?? 'Plant' }}
          </span>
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
        <span v-if="plant?.species" class="text-sm text-gray-500 dark:text-gray-400">
          {{ plant.species }}
        </span>
      </h1>
      <div v-if="plant" class="flex flex-wrap items-center gap-2 text-sm">
        <RouterLink
          v-if="environment"
          :to="`/environment/${environment.id}`"
          class="font-medium text-emerald-700 hover:underline dark:text-emerald-400"
        >
          {{ environment.name }}
        </RouterLink>
        <RouterLink
          v-else-if="crop"
          :to="`/crop/${crop.id}`"
          class="font-medium text-emerald-700 hover:underline dark:text-emerald-400"
        >
          {{ crop.name ?? `Crop ${crop.id}` }}
        </RouterLink>
        <span v-if="node" class="text-xs text-gray-500 dark:text-gray-400">
          {{ connectivity.label }} · Last seen
          {{ node.last_seen_at != null ? formatDate(node.last_seen_at) : 'never' }}
        </span>
      </div>
    </div>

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
            :environment-temperature="charts.latestEnvironmentTemperature.value"
            :environment-humidity="charts.latestEnvironmentHumidity.value"
          />
          <LiveTemperatureStatus
            v-else-if="widget.kind === 'live-temperature'"
            :latest-environment-temperature="charts.latestEnvironmentTemperature.value"
            :latest-soil-temperature="latestReading?.soil_temperature ?? null"
          />
          <LiveMoistureStatus
            v-else-if="widget.kind === 'live-moisture'"
            :latest-environment-humidity="charts.latestEnvironmentHumidity.value"
            :latest-soil-moisture="latestReading?.soil_moisture ?? null"
          />
          <ReadingsByStageStatus
            v-else-if="widget.kind === 'readings-by-stage'"
            :stage-count="history.stageSummaries.value.length"
          />
          <PlantHistoryStatus
            v-else
            :count="history.records.value.length"
          />
        </template>

        <template #default="{ widget }">
          <PlantSummaryWidget
            v-if="widget.kind === 'plant-summary'"
            :reading="latestReading"
            :environment-temperature="charts.latestEnvironmentTemperature.value"
            :environment-humidity="charts.latestEnvironmentHumidity.value"
          />
          <LiveTemperatureWidget
            v-else-if="widget.kind === 'live-temperature'"
            :chart-data="charts.temperatureChartData.value"
            :series="charts.temperatureChartSeries"
            :bands="charts.temperatureRelayBands.value"
            :value-bands="charts.temperatureValueBands.value"
            :x-range="charts.xRange.value"
            :latest-environment-temperature="charts.latestEnvironmentTemperature.value"
            :latest-soil-temperature="latestReading?.soil_temperature ?? null"
          />
          <LiveMoistureWidget
            v-else-if="widget.kind === 'live-moisture'"
            :chart-data="charts.moistureChartData.value"
            :series="charts.moistureChartSeries"
            :value-bands="charts.moistureValueBands.value"
            :axis-ranges="{ right: moistureAxisRange }"
            :x-range="charts.xRange.value"
            :latest-environment-humidity="charts.latestEnvironmentHumidity.value"
            :latest-soil-moisture="latestReading?.soil_moisture ?? null"
          />
          <ReadingsByStageWidget
            v-else-if="widget.kind === 'readings-by-stage'"
            :stages="history.stageSummaries.value"
          />
          <PlantHistoryWidget
            v-else
            :records="history.recordsNewestFirst.value"
          />
        </template>

        <template #footer="{ stateFor }">
          <ChartDensitySlider
            v-if="showDensitySlider(stateFor)"
            v-model="charts.plotDetail.value"
            :min="charts.bucketMin"
            :max="charts.bucketMax"
            :step="charts.bucketStep"
            :label="charts.bucketLabel.value"
          />
        </template>
      </WidgetBoard>
    </template>
  </div>
</template>

<style scoped></style>
