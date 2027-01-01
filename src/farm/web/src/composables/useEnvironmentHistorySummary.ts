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
  EnvironmentHistoryDay,
  EnvironmentHistoryEvent,
} from '@/api/types.gen';
import { EnvironmentHistory as EnvironmentHistoryService } from '@/api/sdk.gen';

export const ENVIRONMENT_HISTORY_SUMMARY_DAYS = 7;
export const ENVIRONMENT_HISTORY_POLL_INTERVAL_MS = 60_000;

interface EnvironmentHistorySummaryEntry {
  environmentId: number;
  days: Ref<EnvironmentHistoryDay[]>;
  events: Ref<EnvironmentHistoryEvent[]>;
  consumers: number;
  pollTimer: number | null;
}

const entries = new Map<number, EnvironmentHistorySummaryEntry>();

function createEntry(environmentId: number): EnvironmentHistorySummaryEntry {
  return {
    environmentId,
    days: ref<EnvironmentHistoryDay[]>([]),
    events: ref<EnvironmentHistoryEvent[]>([]),
    consumers: 0,
    pollTimer: null,
  };
}

async function loadSummary(entry: EnvironmentHistorySummaryEntry): Promise<void> {
  try {
    const result = await EnvironmentHistoryService.getEnvironmentHistorySummary({
      path: { environmentId: entry.environmentId },
      query: { days: ENVIRONMENT_HISTORY_SUMMARY_DAYS },
    });
    if (result.error) throw result.error;
    if (entries.get(entry.environmentId) !== entry) return;
    entry.days.value = result.data?.days ?? [];
    entry.events.value = result.data?.events ?? [];
  } catch (err) {
    console.error(err);
  }
}

function acquireEntry(environmentId: number): EnvironmentHistorySummaryEntry {
  const existing = entries.get(environmentId);
  if (existing) {
    existing.consumers += 1;
    return existing;
  }
  const entry = createEntry(environmentId);
  entries.set(environmentId, entry);
  entry.consumers = 1;
  void loadSummary(entry);
  if (typeof window !== 'undefined') {
    entry.pollTimer = window.setInterval(() => {
      void loadSummary(entry);
    }, ENVIRONMENT_HISTORY_POLL_INTERVAL_MS);
  }
  return entry;
}

function releaseEntry(environmentId: number): void {
  const entry = entries.get(environmentId);
  if (!entry) return;
  entry.consumers -= 1;
  if (entry.consumers > 0) return;
  if (entry.pollTimer !== null) {
    window.clearInterval(entry.pollTimer);
    entry.pollTimer = null;
  }
  entries.delete(environmentId);
}

/**
 * Owns the 7-day daily summary and event log for one environment. Consumers
 * for the same environment share one fetch and one polling timer.
 */
export function useEnvironmentHistorySummary(
  environmentId: MaybeRefOrGetter<number | null>,
) {
  const current = shallowRef<EnvironmentHistorySummaryEntry | null>(null);
  let heldId: number | null = null;

  function releaseHeld(): void {
    if (heldId == null) return;
    releaseEntry(heldId);
    heldId = null;
    current.value = null;
  }

  watch(
    () => toValue(environmentId),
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

  const days = computed<EnvironmentHistoryDay[]>(
    () => current.value?.days.value ?? [],
  );
  const events = computed<EnvironmentHistoryEvent[]>(
    () => current.value?.events.value ?? [],
  );

  async function refresh(): Promise<void> {
    const entry = current.value;
    if (!entry) return;
    await loadSummary(entry);
  }

  return { days, events, refresh };
}
