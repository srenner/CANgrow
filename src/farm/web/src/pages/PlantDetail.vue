<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import { RouterLink, useRoute } from 'vue-router';
import type {
  CropPublic,
  EnvironmentPublic,
  NodePublic,
  PlantPublic,
} from '@/api/types.gen';
import {
  Crop as CropService,
  Environment as EnvironmentService,
  Node as NodeService,
} from '@/api/sdk.gen';
import CanNodeIcon from '@/components/CanNodeIcon.vue';
import ChartDensitySlider from '@/components/charts/ChartDensitySlider.vue';
import LiveChart, { type LiveChartSeries } from '@/components/LiveChart.vue';
import { useDateFormatter } from '@/composables/useDateFormatter';
import { useLiveCache } from '@/composables/useLiveCache';
import { useLiveChartData } from '@/composables/useLiveChartData';
import { apiErrorMessage } from '@/util/apiError';
import {
  ALL_POINTS_BUCKET_MS,
  DEFAULT_BUCKET_MS,
  MAX_BUCKET_MS,
  MIN_BUCKET_MS,
} from '@/util/downsample';
import { connectivityMeta, nodeConnectivity } from '@/util/nodes';
import type { AlignedData } from 'uplot';

interface PlantLiveReading {
  plant_id: number;
  soil_moisture: number | null;
  soil_temperature: number | null;
  sensor_fault: boolean;
  datetime: number;
}

const API_BASE = 'http://localhost:8000';

const route = useRoute();
const id = computed(() => Number.parseInt(route.params.id as string, 10));

const plant = ref<PlantPublic | null>(null);
const node = ref<NodePublic | null>(null);
const environment = ref<EnvironmentPublic | null>(null);
const crop = ref<CropPublic | null>(null);
const latestReading = ref<PlantLiveReading | null>(null);
const loading = ref(false);
const error = ref<string | null>(null);
const { formatDate } = useDateFormatter();

const liveReadings = useLiveCache<PlantLiveReading>(
  (reading) => reading.soil_moisture ?? 0,
  (reading) => reading.datetime,
  15 * 60 * 1000,
);

function toChartData(records: PlantLiveReading[]): AlignedData {
  return [
    records.map((record) => record.datetime),
    records.map((record) => record.soil_moisture ?? null),
    records.map((record) => record.soil_temperature ?? null),
  ] as AlignedData;
}

function downsamplePlantReadings(
  records: PlantLiveReading[],
  bucketMs: number,
): PlantLiveReading[] {
  if (bucketMs <= 0) return records;
  const result: PlantLiveReading[] = [];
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

const liveChartSeries: LiveChartSeries[] = [
  { label: 'Soil moisture', unit: 'raw', axis: 'left' },
  { label: 'Soil temperature', unit: '°C', colorVar: '--chart-line-2', axis: 'right' },
];

const {
  plotDetail,
  bucketLabel,
  chartData,
  xRange,
  bucketMin,
  bucketMax,
  bucketStep,
} = useLiveChartData<PlantLiveReading>({
  records: liveReadings.items,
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

const connectivity = computed(() =>
  connectivityMeta(nodeConnectivity(node.value?.last_seen_at ?? null)),
);

let socket: WebSocket | null = null;

onMounted(() => {
  void loadPlant();
  socket = new WebSocket('ws://localhost:8000/live/ws/plant-history/' + id.value);
  socket.onmessage = (event) => {
    const reading = JSON.parse(event.data) as PlantLiveReading;
    latestReading.value = reading;
    liveReadings.add(reading);
  };
  socket.onerror = (socketError) => {
    console.error('WebSocket error:', socketError);
  };
});

onBeforeUnmount(() => {
  socket?.close();
  socket = null;
});

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`);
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
      loadEnvironment(),
      loadCrop(),
      loadLiveReadings(),
    ]);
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

async function loadEnvironment(): Promise<void> {
  const environmentId = plant.value?.environment_id;
  if (environmentId == null) {
    environment.value = null;
    return;
  }
  try {
    const result = await EnvironmentService.getEnvironment({
      path: { id: environmentId },
    });
    if (!result.error) environment.value = result.data ?? null;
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

async function loadLiveReadings(): Promise<void> {
  try {
    const records = await getJson<PlantLiveReading[]>(
      `/live/plant-history/${id.value}`,
    );
    if (!records.length) return;
    latestReading.value = records[records.length - 1] ?? null;
    records.forEach((record) => liveReadings.add(record));
  } catch (err) {
    console.error(err);
  }
}

function formatMeasurement(value: number | null | undefined, digits = 1): string {
  return value == null ? '—' : value.toFixed(digits);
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
        <span class="text-xl font-semibold text-gray-900 dark:text-gray-100">
          {{ plant?.name ?? 'Plant' }}
        </span>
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
            <span class="text-xs text-gray-500 dark:text-gray-400">raw</span>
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

      <section>
        <LiveChart :data="chartData" :series="liveChartSeries" :x-range="xRange" />
        <ChartDensitySlider
          v-model="plotDetail"
          :min="bucketMin"
          :max="bucketMax"
          :step="bucketStep"
          :label="bucketLabel"
        />
      </section>
    </div>
  </div>
</template>

<style scoped></style>
