import {
  computed,
  onBeforeUnmount,
  onMounted,
  ref,
  toValue,
  watch,
  type MaybeRefOrGetter,
} from 'vue';
import type {
  CropStageHistoryPublic,
  PlantHistoryPublic,
} from '@/api/types.gen';
import {
  Crop as CropService,
  Plant as PlantService,
} from '@/api/sdk.gen';
import { recordJsonBytes } from '@/composables/useDataRate';
import type { PlantLiveReading } from '@/util/plantReadings';

export const PLANT_HISTORY_POLL_INTERVAL_MS = 60_000;

export type PlantHistoryRow = PlantHistoryPublic & {
  soil_moisture_percent: number | null;
};

export interface StageSummary {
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

function toHistoryRow(row: PlantHistoryPublic): PlantHistoryRow {
  const extra = row as PlantHistoryPublic & {
    soil_moisture_percent?: number | null;
  };
  return {
    ...row,
    soil_moisture_percent: extra.soil_moisture_percent ?? null,
  };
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

/** Owns persisted plant history, stage history, aggregations, and minute polling. */
export function usePlantHistoryData(
  plantId: MaybeRefOrGetter<number | null>,
  cropId: MaybeRefOrGetter<number | null>,
) {
  const records = ref<PlantHistoryRow[]>([]);
  const stageHistory = ref<CropStageHistoryPublic[]>([]);
  const latestFromHistory = ref<PlantLiveReading | null>(null);
  let pollTimer: number | undefined;

  const recordsNewestFirst = computed(() =>
    [...records.value].sort((a, b) => b.datetime - a.datetime),
  );

  const stageSummaries = computed<StageSummary[]>(() =>
    stageHistory.value.map((entry) => {
      const rows = records.value.filter(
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

  async function loadHistory(): Promise<void> {
    const id = toValue(plantId);
    if (id == null) {
      records.value = [];
      latestFromHistory.value = null;
      return;
    }
    try {
      const result = await PlantService.listPlantHistory({
        path: { id },
        query: { limit: 5000 },
      });
      if (result.error) throw result.error;
      if (toValue(plantId) !== id) return;
      recordJsonBytes(result.data ?? []);
      records.value = (result.data ?? []).map(toHistoryRow);
      const latest = records.value[records.value.length - 1];
      if (latest) {
        latestFromHistory.value = { ...latest, sensor_fault: false };
      }
    } catch (err) {
      console.error(err);
    }
  }

  async function loadStages(): Promise<void> {
    const id = toValue(cropId);
    if (id == null) {
      stageHistory.value = [];
      return;
    }
    try {
      const result = await CropService.listCropStageHistory({
        path: { id },
      });
      if (result.error) throw result.error;
      if (toValue(cropId) !== id) return;
      recordJsonBytes(result.data ?? []);
      stageHistory.value = result.data ?? [];
    } catch (err) {
      console.error(err);
    }
  }

  async function refresh(): Promise<void> {
    await Promise.all([loadHistory(), loadStages()]);
  }

  watch(
    () => toValue(plantId),
    () => {
      void loadHistory();
    },
    { immediate: true },
  );

  watch(
    () => toValue(cropId),
    () => {
      void loadStages();
    },
    { immediate: true },
  );

  onMounted(() => {
    pollTimer = window.setInterval(() => {
      void refresh();
    }, PLANT_HISTORY_POLL_INTERVAL_MS);
  });

  onBeforeUnmount(() => {
    if (pollTimer !== undefined) {
      window.clearInterval(pollTimer);
      pollTimer = undefined;
    }
  });

  return {
    records,
    recordsNewestFirst,
    stageHistory,
    stageSummaries,
    latestFromHistory,
    refresh,
  };
}
