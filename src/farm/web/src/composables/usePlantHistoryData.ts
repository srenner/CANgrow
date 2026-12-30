import {
  computed,
  onBeforeUnmount,
  ref,
  shallowRef,
  toValue,
  watch,
  type ComputedRef,
  type MaybeRefOrGetter,
  type Ref,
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

interface PlantHistoryEntry {
  key: string;
  plantId: number;
  cropId: number | null;
  records: Ref<PlantHistoryRow[]>;
  stageHistory: Ref<CropStageHistoryPublic[]>;
  latestFromHistory: Ref<PlantLiveReading | null>;
  recordsNewestFirst: ComputedRef<PlantHistoryRow[]>;
  stageSummaries: ComputedRef<StageSummary[]>;
  consumers: number;
  pollTimer: number | null;
}

const entries = new Map<string, PlantHistoryEntry>();

function entryKey(plantId: number, cropId: number | null): string {
  return `${plantId}:${cropId ?? ''}`;
}

function createEntry(
  key: string,
  plantId: number,
  cropId: number | null,
): PlantHistoryEntry {
  const records = ref<PlantHistoryRow[]>([]);
  const stageHistory = ref<CropStageHistoryPublic[]>([]);
  const latestFromHistory = ref<PlantLiveReading | null>(null);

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

  return {
    key,
    plantId,
    cropId,
    records,
    stageHistory,
    latestFromHistory,
    recordsNewestFirst,
    stageSummaries,
    consumers: 0,
    pollTimer: null,
  };
}

async function loadHistory(entry: PlantHistoryEntry): Promise<void> {
  try {
    const result = await PlantService.listPlantHistory({
      path: { id: entry.plantId },
      query: { limit: 5000 },
    });
    if (result.error) throw result.error;
    if (entries.get(entry.key) !== entry) return;
    recordJsonBytes(result.data ?? []);
    entry.records.value = (result.data ?? []).map(toHistoryRow);
    const latest = entry.records.value[entry.records.value.length - 1];
    if (latest) {
      entry.latestFromHistory.value = { ...latest, sensor_fault: false };
    }
  } catch (err) {
    console.error(err);
  }
}

async function loadStages(entry: PlantHistoryEntry): Promise<void> {
  if (entry.cropId == null) {
    entry.stageHistory.value = [];
    return;
  }
  try {
    const result = await CropService.listCropStageHistory({
      path: { id: entry.cropId },
    });
    if (result.error) throw result.error;
    if (entries.get(entry.key) !== entry) return;
    recordJsonBytes(result.data ?? []);
    entry.stageHistory.value = result.data ?? [];
  } catch (err) {
    console.error(err);
  }
}

async function refreshEntry(entry: PlantHistoryEntry): Promise<void> {
  await Promise.all([loadHistory(entry), loadStages(entry)]);
}

function acquireEntry(
  plantId: number,
  cropId: number | null,
): PlantHistoryEntry {
  const key = entryKey(plantId, cropId);
  const existing = entries.get(key);
  if (existing) {
    existing.consumers += 1;
    return existing;
  }

  const entry = createEntry(key, plantId, cropId);
  entries.set(key, entry);
  entry.consumers = 1;
  void loadHistory(entry);
  void loadStages(entry);
  if (typeof window !== 'undefined') {
    entry.pollTimer = window.setInterval(() => {
      void refreshEntry(entry);
    }, PLANT_HISTORY_POLL_INTERVAL_MS);
  }
  return entry;
}

function releaseEntry(key: string): void {
  const entry = entries.get(key);
  if (!entry) return;
  entry.consumers -= 1;
  if (entry.consumers > 0) return;
  if (entry.pollTimer !== null) {
    window.clearInterval(entry.pollTimer);
    entry.pollTimer = null;
  }
  entries.delete(key);
}

/**
 * Owns persisted plant history, stage history, aggregations, and minute polling.
 * Consumers for the same plant/crop share one fetch and one polling timer.
 */
export function usePlantHistoryData(
  plantId: MaybeRefOrGetter<number | null>,
  cropId: MaybeRefOrGetter<number | null>,
) {
  const current = shallowRef<PlantHistoryEntry | null>(null);
  let heldKey: string | null = null;

  function releaseHeld(): void {
    if (heldKey == null) return;
    releaseEntry(heldKey);
    heldKey = null;
    current.value = null;
  }

  watch(
    () => {
      const id = toValue(plantId);
      if (id == null) return null;
      return entryKey(id, toValue(cropId));
    },
    (key) => {
      if (key === heldKey) return;
      releaseHeld();
      if (key == null) return;
      const id = toValue(plantId);
      if (id == null) return;
      heldKey = key;
      current.value = acquireEntry(id, toValue(cropId));
    },
    { immediate: true },
  );

  onBeforeUnmount(() => {
    releaseHeld();
  });

  const records = computed<PlantHistoryRow[]>(
    () => current.value?.records.value ?? [],
  );
  const recordsNewestFirst = computed<PlantHistoryRow[]>(
    () => current.value?.recordsNewestFirst.value ?? [],
  );
  const stageHistory = computed<CropStageHistoryPublic[]>(
    () => current.value?.stageHistory.value ?? [],
  );
  const stageSummaries = computed<StageSummary[]>(
    () => current.value?.stageSummaries.value ?? [],
  );
  const latestFromHistory = computed<PlantLiveReading | null>(
    () => current.value?.latestFromHistory.value ?? null,
  );

  async function refresh(): Promise<void> {
    const entry = current.value;
    if (!entry) return;
    await refreshEntry(entry);
  }

  return {
    records,
    recordsNewestFirst,
    stageHistory,
    stageSummaries,
    latestFromHistory,
    refresh,
  };
}
