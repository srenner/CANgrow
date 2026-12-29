<script setup lang="ts">
import { computed, nextTick, ref } from 'vue';
import { RouterLink, useRoute } from 'vue-router';
import { CheckIcon, PencilIcon, XMarkIcon } from '@heroicons/vue/24/outline';
import LiveSensorsStatus from '@/components/plant/widgets/LiveSensorsStatus.vue';
import LiveSensorsWidget from '@/components/plant/widgets/LiveSensorsWidget.vue';
import PlantHistoryStatus from '@/components/plant/widgets/PlantHistoryStatus.vue';
import PlantHistoryWidget from '@/components/plant/widgets/PlantHistoryWidget.vue';
import PlantSummaryStatus from '@/components/plant/widgets/PlantSummaryStatus.vue';
import PlantSummaryWidget from '@/components/plant/widgets/PlantSummaryWidget.vue';
import PlantWidgetIcon from '@/components/plant/widgets/PlantWidgetIcon.vue';
import { PLANT_WIDGETS } from '@/components/plant/widgets/registry';
import EntityIcon from '@/components/ui/EntityIcon.vue';
import PageTitle from '@/components/ui/PageTitle.vue';
import DataRateBadge from '@/components/widgets/DataRateBadge.vue';
import WidgetBoard from '@/components/widgets/WidgetBoard.vue';
import { useEnvironmentSchedule } from '@/composables/useEnvironmentSchedule';
import { usePlantHistoryData } from '@/composables/usePlantHistoryData';
import { usePlantLiveCharts } from '@/composables/usePlantLiveCharts';
import { usePlantPage } from '@/composables/usePlantPage';
import { apiErrorMessage } from '@/util/apiError';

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
          <LiveSensorsStatus
            v-else-if="widget.kind === 'live-sensors'"
            :latest-environment-temperature="charts.latestEnvironmentTemperature.value"
            :latest-soil-temperature="latestReading?.soil_temperature ?? null"
            :latest-environment-humidity="charts.latestEnvironmentHumidity.value"
            :latest-soil-moisture="latestReading?.soil_moisture ?? null"
          />
          <PlantHistoryStatus
            v-else
            :count="history.records.value.length"
            :stage-count="history.stageSummaries.value.length"
          />
        </template>

        <template #default="{ widget }">
          <PlantSummaryWidget
            v-if="widget.kind === 'plant-summary'"
            :reading="latestReading"
            :environment="environment"
            :node="node"
            :environment-temperature="charts.latestEnvironmentTemperature.value"
            :environment-humidity="charts.latestEnvironmentHumidity.value"
          />
          <LiveSensorsWidget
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
          <PlantHistoryWidget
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
