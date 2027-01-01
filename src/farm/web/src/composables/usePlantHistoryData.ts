import {
  computed,
  onBeforeUnmount,
  ref,
  shallowRef,
  toValue,
  watch,
  type MaybeRefOrGetter,
  type Ref,
} from 'vue';
import type {
  PlantHistoryDay,
  PlantHistoryEvent,
  PlantHistoryStageSummary,
} from '@/api/types.gen';
import { Plant as PlantService } from '@/api/sdk.gen';

export const PLANT_HISTORY_SUMMARY_DAYS = 7;
export const PLANT_HISTORY_POLL_INTERVAL_MS = 60_000;

interface PlantHistorySummaryEntry {
  plantId: number;
  days: Ref<PlantHistoryDay[]>;
  events: Ref<PlantHistoryEvent[]>;
  stages: Ref<PlantHistoryStageSummary[]>;
  consumers: number;
  pollTimer: number | null;
}

const entries = new Map<number, PlantHistorySummaryEntry>();

function createEntry(plantId: number): PlantHistorySummaryEntry {
  return {
    plantId,
    days: ref<PlantHistoryDay[]>([]),
    events: ref<PlantHistoryEvent[]>([]),
    stages: ref<PlantHistoryStageSummary[]>([]),
    consumers: 0,
    pollTimer: null,
  };
}

async function loadSummary(entry: PlantHistorySummaryEntry): Promise<void> {
  try {
    const result = await PlantService.getPlantHistorySummary({
      path: { id: entry.plantId },
      query: { days: PLANT_HISTORY_SUMMARY_DAYS },
    });
    if (result.error) throw result.error;
    if (entries.get(entry.plantId) !== entry) return;
    entry.days.value = result.data?.days ?? [];
    entry.events.value = result.data?.events ?? [];
    entry.stages.value = result.data?.stages ?? [];
  } catch (err) {
    console.error(err);
  }
}

function acquireEntry(plantId: number): PlantHistorySummaryEntry {
  const existing = entries.get(plantId);
  if (existing) {
    existing.consumers += 1;
    return existing;
  }
  const entry = createEntry(plantId);
  entries.set(plantId, entry);
  entry.consumers = 1;
  void loadSummary(entry);
  if (typeof window !== 'undefined') {
    entry.pollTimer = window.setInterval(() => {
      void loadSummary(entry);
    }, PLANT_HISTORY_POLL_INTERVAL_MS);
  }
  return entry;
}

function releaseEntry(plantId: number): void {
  const entry = entries.get(plantId);
  if (!entry) return;
  entry.consumers -= 1;
  if (entry.consumers > 0) return;
  if (entry.pollTimer !== null) {
    window.clearInterval(entry.pollTimer);
    entry.pollTimer = null;
  }
  entries.delete(plantId);
}

/**
 * Owns the 7-day daily summary, event log, and stage readings for one plant.
 * Consumers for the same plant share one fetch and one polling timer.
 */
export function usePlantHistorySummary(
  plantId: MaybeRefOrGetter<number | null>,
) {
  const current = shallowRef<PlantHistorySummaryEntry | null>(null);
  let heldId: number | null = null;

  function releaseHeld(): void {
    if (heldId == null) return;
    releaseEntry(heldId);
    heldId = null;
    current.value = null;
  }

  watch(
    () => toValue(plantId),
    (id) => {
      if (id === heldId) return;
      releaseHeld();
      if (id == null) return;
      heldId = id;
      current.value = acquireEntry(id);
    },
    { immediate: true },
  );

  onBeforeUnmount(() => {
    releaseHeld();
  });

  const days = computed<PlantHistoryDay[]>(
    () => current.value?.days.value ?? [],
  );
  const events = computed<PlantHistoryEvent[]>(
    () => current.value?.events.value ?? [],
  );
  const stages = computed<PlantHistoryStageSummary[]>(
    () => current.value?.stages.value ?? [],
  );

  async function refresh(): Promise<void> {
    const entry = current.value;
    if (!entry) return;
    await loadSummary(entry);
  }

  return { days, events, stages, refresh };
}
