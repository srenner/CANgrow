<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue';
import { RouterLink, useRoute } from 'vue-router';
import { CheckIcon, PencilIcon, XMarkIcon } from '@heroicons/vue/24/outline';
import type {
  ActiveTargets,
  CropPublic,
  CropStageHistoryPublic,
  EnvironmentHistoryPublic,
  EnvironmentPublic,
  NodePublic,
  PlantHistoryPublic,
  PlantPublic,
} from '@/api/types.gen';
import {
  Crop as CropService,
  Environment as EnvironmentService,
  Node as NodeService,
  Plant as PlantService,
} from '@/api/sdk.gen';
import CanNodeIcon from '@/components/CanNodeIcon.vue';
import ChartDensitySlider from '@/components/charts/ChartDensitySlider.vue';
import type { ValueBand } from '@/components/charts/valueBandsPlugin';
import LiveChart, { type LiveChartSeries } from '@/components/LiveChart.vue';
import { useDarkMode } from '@/composables/useDarkMode';
import { useDateFormatter } from '@/composables/useDateFormatter';
import { useEnvironmentLiveFeed } from '@/composables/useEnvironmentLiveFeed';
import { useLiveChartData } from '@/composables/useLiveChartData';
import { usePlantLiveFeed } from '@/composables/usePlantLiveFeed';
import { apiErrorMessage } from '@/util/apiError';
import { lineBandColor } from '@/util/chartColors';
import {
  ALL_POINTS_BUCKET_MS,
  DEFAULT_BUCKET_MS,
  MAX_BUCKET_MS,
  MIN_BUCKET_MS,
} from '@/util/downsample';
import { connectivityMeta, nodeConnectivity } from '@/util/nodes';
import type { PlantLiveReading } from '@/util/plantReadings';
import type { AlignedData } from 'uplot';

const API_BASE = 'http://localhost:8000';

const route = useRoute();
const id = computed(() => Number.parseInt(route.params.id as string, 10));

const plant = ref<PlantPublic | null>(null);
const node = ref<NodePublic | null>(null);
const environment = ref<EnvironmentPublic | null>(null);
const crop = ref<CropPublic | null>(null);
const historyLatest = ref<PlantLiveReading | null>(null);
const historyRecords = ref<PlantHistoryRow[]>([]);
const stageHistory = ref<CropStageHistoryPublic[]>([]);
const activeTargets = ref<ActiveTargets | null>(null);
const loading = ref(false);
const error = ref<string | null>(null);
const editingName = ref(false);
const nameInput = ref('');
const savingName = ref(false);
const renameError = ref<string | null>(null);
const nameInputEl = ref<HTMLInputElement | null>(null);
const { formatDate } = useDateFormatter();
const { isDark } = useDarkMode();

const environmentId = computed(
  () => plant.value?.environment_id ?? crop.value?.environment_id ?? null,
);

const plantLive = usePlantLiveFeed(id);
const environmentLive = useEnvironmentLiveFeed(environmentId);

const latestReading = computed<PlantLiveReading | null>(
  () => plantLive.latest.value ?? historyLatest.value,
);
const latestEnvironmentTemperature = computed(
  () => environmentLive.latest.value?.temperature ?? null,
);
const latestEnvironmentHumidity = computed(
  () => environmentLive.latest.value?.humidity ?? null,
);

type PlantHistoryRow = PlantHistoryPublic & {
  soil_moisture_percent: number | null;
};

type PlantChartPoint = Pick<
  PlantLiveReading,
  'datetime' | 'soil_moisture' | 'soil_temperature'
> & {
  environment_temperature: number | null;
  environment_humidity: number | null;
};

function toHistoryRow(row: PlantHistoryPublic): PlantHistoryRow {
  const extra = row as PlantHistoryPublic & {
    soil_moisture_percent?: number | null;
  };
  return {
    ...row,
    soil_moisture_percent: extra.soil_moisture_percent ?? null,
  };
}

const historyRecordsNewestFirst = computed(() =>
  [...historyRecords.value].sort((a, b) => b.datetime - a.datetime),
);

interface StageSummary {
  id: number;
  stageName: string;
  enteredAt: number;
  leftAt: number | null;
  count: number;
  moistureAvg: number | null;
  moistureMin: number | null;
  moistureMax: number | null;
  temperatureAvg: number | null;
  temperatureMin: number | null;
  temperatureMax: number | null;
}

function aggregate(values: (number | null)[]): {
  avg: number | null;
  min: number | null;
  max: number | null;
} {
  const present = values.filter((value): value is number => value != null);
  if (!present.length) return { avg: null, min: null, max: null };
  return {
    avg: present.reduce((sum, value) => sum + value, 0) / present.length,
    min: Math.min(...present),
    max: Math.max(...present),
  };
}

const stageSummaries = computed<StageSummary[]>(() =>
  stageHistory.value.map((entry) => {
    const rows = historyRecords.value.filter(
      (row) =>
        row.datetime >= entry.entered_at &&
        (entry.left_at == null || row.datetime < entry.left_at),
    );
    const moisture = aggregate(rows.map((row) => row.soil_moisture));
    const temperature = aggregate(rows.map((row) => row.soil_temperature));
    return {
      id: entry.id,
      stageName: entry.stage_name ?? `Stage ${entry.stage_id}`,
      enteredAt: entry.entered_at,
      leftAt: entry.left_at ?? null,
      count: rows.length,
      moistureAvg: moisture.avg,
      moistureMin: moisture.min,
      moistureMax: moisture.max,
      temperatureAvg: temperature.avg,
      temperatureMin: temperature.min,
      temperatureMax: temperature.max,
    };
  }),
);

function nearestEnvironmentReading(
  records: EnvironmentHistoryPublic[],
  datetime: number,
): EnvironmentHistoryPublic | null {
  if (!records.length) return null;
  let lo = 0;
  let hi = records.length - 1;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if ((records[mid]?.datetime ?? 0) < datetime) lo = mid + 1;
    else hi = mid;
  }
  const candidates = [records[lo], records[lo - 1]].filter(
    (record): record is EnvironmentHistoryPublic => record != null,
  );
  let best: EnvironmentHistoryPublic | null = null;
  for (const candidate of candidates) {
    if (!best || Math.abs(candidate.datetime - datetime) < Math.abs(best.datetime - datetime)) {
      best = candidate;
    }
  }
  if (!best || Math.abs(best.datetime - datetime) > 5000) return null;
  return best;
}

/** Combine the plant and environment live feeds on the plant's sample clock. */
const chartRecords = computed<PlantChartPoint[]>(() => {
  const environmentRecords = environmentLive.items.value;
  return plantLive.items.value
    .map((record) => {
      const environmentRecord = nearestEnvironmentReading(
        environmentRecords,
        record.datetime,
      );
      return {
        datetime: record.datetime,
        soil_moisture: record.soil_moisture,
        soil_temperature: record.soil_temperature,
        environment_temperature: environmentRecord?.temperature ?? null,
        environment_humidity: environmentRecord?.humidity ?? null,
      };
    })
    .sort((a, b) => a.datetime - b.datetime);
});

function toChartData(records: PlantChartPoint[]): AlignedData {
  return [
    records.map((record) => record.datetime),
    records.map((record) => record.environment_temperature ?? null),
    records.map((record) => record.soil_temperature ?? null),
    records.map((record) => record.soil_moisture ?? null),
    records.map((record) => record.environment_humidity ?? null),
  ] as AlignedData;
}

function downsamplePlantReadings(
  records: PlantChartPoint[],
  bucketMs: number,
): PlantChartPoint[] {
  if (bucketMs <= 0) return records;
  const result: PlantChartPoint[] = [];
  let lastBucket = -1;
  for (const record of records) {
    const bucket = Math.floor(record.datetime / bucketMs);
    if (bucket !== lastBucket) {
      result.push(record);
      lastBucket = bucket;
    }
  }
  return result;
}

const temperatureChartSeries: LiveChartSeries[] = [
  { label: 'Environment temperature', unit: '°C', colorVar: '--chart-line-3', axis: 'left' },
  { label: 'Soil temperature', unit: '°C', colorVar: '--chart-line', axis: 'left' },
];

const moistureChartSeries: LiveChartSeries[] = [
  { label: 'Environment humidity', unit: '%', colorVar: '--chart-line-3', axis: 'left' },
  { label: 'Soil moisture', colorVar: '--chart-line-2', axis: 'right' },
];

function expectedRange(
  target: number | null | undefined,
  tolerance: number | null | undefined,
): { min: number; max: number } | null {
  if (target == null || tolerance == null) return null;
  return { min: target - tolerance, max: target + tolerance };
}

const environmentTemperatureRange = computed(() =>
  expectedRange(
    activeTargets.value?.target_temperature,
    activeTargets.value?.temperature_tolerance,
  ),
);

const environmentHumidityRange = computed(() =>
  expectedRange(
    activeTargets.value?.target_humidity,
    activeTargets.value?.humidity_tolerance,
  ),
);

const temperatureValueBands = computed<ValueBand[]>(() =>
  environmentTemperatureRange.value
    ? [{
        ...environmentTemperatureRange.value,
        color: lineBandColor('--chart-line-3', isDark.value),
        padding: 2,
      }]
    : [],
);

const moistureValueBands = computed<ValueBand[]>(() =>
  environmentHumidityRange.value
    ? [{
        ...environmentHumidityRange.value,
        color: lineBandColor('--chart-line-3', isDark.value),
        padding: 2,
      }]
    : [],
);

const {
  plotDetail,
  bucketLabel,
  chartData,
  xRange,
  bucketMin,
  bucketMax,
  bucketStep,
} = useLiveChartData<PlantChartPoint>({
  records: chartRecords,
  getTime: (record) => record.datetime,
  toAlignedData: toChartData,
  downsample: downsamplePlantReadings,
  density: {
    min: ALL_POINTS_BUCKET_MS,
    max: MAX_BUCKET_MS,
    step: MIN_BUCKET_MS,
    default: DEFAULT_BUCKET_MS,
  },
});

const temperatureChartData = computed<AlignedData>(() => {
  const [x, environmentTemperature, soilTemperature] = chartData.value;
  return [x ?? [], environmentTemperature ?? [], soilTemperature ?? []] as AlignedData;
});

const moistureChartData = computed<AlignedData>(() => {
  const [x, , , soilMoisture, environmentHumidity] = chartData.value;
  return [x ?? [], environmentHumidity ?? [], soilMoisture ?? []] as AlignedData;
});

const connectivity = computed(() =>
  connectivityMeta(nodeConnectivity(node.value?.last_seen_at ?? null)),
);

const HISTORY_POLL_INTERVAL_MS = 60_000;
let historyPollTimer: number | undefined;

async function refreshHistoryData(): Promise<void> {
  await Promise.all([
    loadHistoryReadings(),
    loadStageHistory(),
    loadEnvironmentSchedule(),
  ]);
}

onMounted(() => {
  void loadPlant();
  historyPollTimer = window.setInterval(() => {
    void refreshHistoryData();
  }, HISTORY_POLL_INTERVAL_MS);
});

onBeforeUnmount(() => {
  if (historyPollTimer !== undefined) {
    window.clearInterval(historyPollTimer);
    historyPollTimer = undefined;
  }
});

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`);
  if (!response.ok) {
    throw new Error(`Request failed (${response.status})`);
  }
  return (await response.json()) as T;
}

async function patchJson<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    throw new Error(`Request failed (${response.status})`);
  }
  return (await response.json()) as T;
}

async function loadPlant(): Promise<void> {
  loading.value = true;
  error.value = null;
  try {
    plant.value = await getJson<PlantPublic>(`/plant/${id.value}`);
    if (!plant.value) return;

    await Promise.all([
      loadNode(),
      loadCrop(),
      loadHistoryReadings(),
      loadStageHistory(),
    ]);
    await loadEnvironment();
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to load the plant.');
  } finally {
    loading.value = false;
  }
}

async function loadNode(): Promise<void> {
  const nodeId = plant.value?.node_id;
  if (nodeId == null) {
    node.value = null;
    return;
  }
  try {
    const result = await NodeService.getNode({ path: { id: nodeId } });
    if (!result.error) node.value = result.data ?? null;
  } catch (err) {
    console.error(err);
  }
}

async function loadEnvironmentSchedule(): Promise<void> {
  const resolvedEnvironmentId = environmentId.value;
  if (resolvedEnvironmentId == null) {
    activeTargets.value = null;
    return;
  }
  try {
    const result = await EnvironmentService.getEnvironmentActiveSchedule({
      path: { id: resolvedEnvironmentId },
    });
    if (!result.error) activeTargets.value = result.data?.active ?? null;
  } catch (err) {
    console.error(err);
  }
}

async function loadEnvironment(): Promise<void> {
  const resolvedEnvironmentId = environmentId.value;
  if (resolvedEnvironmentId == null) {
    environment.value = null;
    activeTargets.value = null;
    return;
  }
  try {
    const result = await EnvironmentService.getEnvironment({
      path: { id: resolvedEnvironmentId },
    });
    if (!result.error) environment.value = result.data ?? null;
    await loadEnvironmentSchedule();
  } catch (err) {
    console.error(err);
  }
}

async function loadCrop(): Promise<void> {
  const cropId = plant.value?.crop_id;
  if (cropId == null) {
    crop.value = null;
    return;
  }
  try {
    const result = await CropService.getCrop({ path: { id: cropId } });
    if (!result.error) crop.value = result.data ?? null;
  } catch (err) {
    console.error(err);
  }
}

async function loadStageHistory(): Promise<void> {
  const cropId = plant.value?.crop_id;
  if (cropId == null) {
    stageHistory.value = [];
    return;
  }
  try {
    const result = await CropService.listCropStageHistory({
      path: { id: cropId },
    });
    if (result.error) throw result.error;
    stageHistory.value = result.data ?? [];
  } catch (err) {
    console.error(err);
  }
}

async function loadHistoryReadings(): Promise<void> {
  try {
    const result = await PlantService.listPlantHistory({
      path: { id: id.value },
      query: { limit: 5000 },
    });
    if (result.error) throw result.error;
    historyRecords.value = (result.data ?? []).map(toHistoryRow);
    const latest = historyRecords.value[historyRecords.value.length - 1];
    if (latest) {
      historyLatest.value = { ...latest, sensor_fault: false };
    }
  } catch (err) {
    console.error(err);
  }
}

function formatMeasurement(value: number | null | undefined, digits = 1): string {
  return value == null ? '—' : value.toFixed(digits);
}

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
    const data = await patchJson<PlantPublic>(`/plant/${plant.value.id}`, { name });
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
    <div v-else class="space-y-4">
      <section
        class="rounded-lg border border-gray-200 bg-white px-4 py-3 text-sm shadow-sm dark:border-gray-800 dark:bg-gray-900"
      >
        <div class="flex flex-wrap items-center gap-x-6 gap-y-2">
          <div class="flex items-baseline gap-2">
            <span class="text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">
              Soil moisture
            </span>
            <span class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
              {{ formatMeasurement(latestReading?.soil_moisture, 0) }}
            </span>
          </div>
          <div class="flex items-baseline gap-2">
            <span class="text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">
              Soil temp
            </span>
            <span class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
              {{ formatMeasurement(latestReading?.soil_temperature, 1) }}
            </span>
            <span class="text-xs text-gray-500 dark:text-gray-400">°C</span>
          </div>
          <div class="flex items-baseline gap-2">
            <span class="text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">
              Env temp
            </span>
            <span class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
              {{ formatMeasurement(latestEnvironmentTemperature, 1) }}
            </span>
            <span class="text-xs text-gray-500 dark:text-gray-400">°C</span>
          </div>
          <div class="flex items-baseline gap-2">
            <span class="text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">
              Env humidity
            </span>
            <span class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
              {{ formatMeasurement(latestEnvironmentHumidity, 0) }}
            </span>
            <span class="text-xs text-gray-500 dark:text-gray-400">%</span>
          </div>
          <span
            v-if="latestReading?.sensor_fault"
            class="inline-flex items-center rounded-full bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-800 dark:bg-amber-950/40 dark:text-amber-300"
          >
            Sensor fault
          </span>
          <span
            v-if="latestReading"
            class="ml-auto text-xs tabular-nums text-gray-500 dark:text-gray-400"
          >
            as of {{ formatDate(latestReading.datetime) }}
          </span>
        </div>
        <p v-if="!latestReading" class="mt-2 text-xs text-gray-500 dark:text-gray-400">
          Waiting for soil readings from this plant node.
        </p>
      </section>

      <section class="space-y-4">
        <div class="space-y-1">
          <h2 class="text-sm font-semibold text-gray-900 dark:text-gray-100">
            Live Temperature
          </h2>
          <LiveChart
            :data="temperatureChartData"
            :series="temperatureChartSeries"
            :value-bands="temperatureValueBands"
            :x-range="xRange"
          />
        </div>
        <div class="space-y-1">
          <h2 class="text-sm font-semibold text-gray-900 dark:text-gray-100">
            Live Moisture
          </h2>
          <LiveChart
            :data="moistureChartData"
            :series="moistureChartSeries"
            :value-bands="moistureValueBands"
            :x-range="xRange"
          />
        </div>
        <ChartDensitySlider
          v-model="plotDetail"
          :min="bucketMin"
          :max="bucketMax"
          :step="bucketStep"
          :label="bucketLabel"
        />
      </section>

      <section
        v-if="stageSummaries.length"
        class="rounded-lg border border-gray-200 bg-white shadow-sm dark:border-gray-800 dark:bg-gray-900"
      >
        <div class="border-b border-gray-200 px-4 py-3 dark:border-gray-800">
          <h2 class="text-sm font-semibold text-gray-900 dark:text-gray-100">
            Readings by stage
          </h2>
        </div>
        <div class="overflow-auto">
          <table class="table table-sm">
            <thead>
              <tr>
                <th scope="col">Stage</th>
                <th scope="col">Period</th>
                <th scope="col" class="text-right">Readings</th>
                <th scope="col" class="text-right">Moisture (avg · min–max)</th>
                <th scope="col" class="text-right">Soil temp °C (avg · min–max)</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="stage in stageSummaries" :key="stage.id">
                <td class="font-medium">{{ stage.stageName }}</td>
                <td class="text-xs text-gray-500 dark:text-gray-400">
                  {{ formatDate(stage.enteredAt) }} –
                  {{ stage.leftAt != null ? formatDate(stage.leftAt) : 'now' }}
                </td>
                <td class="text-right tabular-nums">{{ stage.count }}</td>
                <td class="text-right tabular-nums">
                  <template v-if="stage.moistureAvg != null">
                    {{ formatMeasurement(stage.moistureAvg, 1) }} ·
                    {{ formatMeasurement(stage.moistureMin, 1) }}–{{ formatMeasurement(stage.moistureMax, 1) }}
                  </template>
                  <template v-else>—</template>
                </td>
                <td class="text-right tabular-nums">
                  <template v-if="stage.temperatureAvg != null">
                    {{ formatMeasurement(stage.temperatureAvg, 1) }} ·
                    {{ formatMeasurement(stage.temperatureMin, 1) }}–{{ formatMeasurement(stage.temperatureMax, 1) }}
                  </template>
                  <template v-else>—</template>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section
        class="rounded-lg border border-gray-200 bg-white shadow-sm dark:border-gray-800 dark:bg-gray-900"
      >
        <div class="flex items-baseline justify-between border-b border-gray-200 px-4 py-3 dark:border-gray-800">
          <h2 class="text-sm font-semibold text-gray-900 dark:text-gray-100">
            Plant history
          </h2>
          <span class="text-xs tabular-nums text-gray-500 dark:text-gray-400">
            {{ historyRecords.length }} persisted readings
          </span>
        </div>
        <p
          v-if="!historyRecords.length"
          class="px-4 py-3 text-xs text-gray-500 dark:text-gray-400"
        >
          No persisted history for this plant yet.
        </p>
        <div v-else class="max-h-80 overflow-auto">
          <table class="table table-sm">
            <thead class="sticky top-0 bg-white dark:bg-gray-900">
              <tr>
                <th scope="col">Time</th>
                <th scope="col" class="text-right">Soil moisture</th>
                <th scope="col" class="text-right">Soil temp °C</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="record in historyRecordsNewestFirst" :key="record.id ?? record.datetime">
                <td class="tabular-nums">{{ formatDate(record.datetime) }}</td>
                <td class="text-right tabular-nums">
                  {{ formatMeasurement(record.soil_moisture, 1) }}
                </td>
                <td class="text-right tabular-nums">
                  {{ formatMeasurement(record.soil_temperature, 1) }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped></style>
