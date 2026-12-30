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
import type { EnvironmentHistoryPublic } from '@/api/types.gen';
import { EnvironmentHistory as EnvironmentHistoryService } from '@/api/sdk.gen';

export const ENVIRONMENT_HISTORY_POLL_INTERVAL_MS = 60_000;

interface EnvironmentHistoryEntry {
  environmentId: number;
  records: Ref<EnvironmentHistoryPublic[]>;
  recordsNewestFirst: ComputedRef<EnvironmentHistoryPublic[]>;
  consumers: number;
  pollTimer: number | null;
}

const entries = new Map<number, EnvironmentHistoryEntry>();

function createEntry(environmentId: number): EnvironmentHistoryEntry {
  const records = ref<EnvironmentHistoryPublic[]>([]);
  const recordsNewestFirst = computed(() =>
    [...records.value].sort((a, b) => b.datetime - a.datetime),
  );
  return {
    environmentId,
    records,
    recordsNewestFirst,
    consumers: 0,
    pollTimer: null,
  };
}

async function loadHistory(entry: EnvironmentHistoryEntry): Promise<void> {
  try {
    const result = await EnvironmentHistoryService.listEnvironmentHistory({
      path: { environmentId: entry.environmentId },
      query: { limit: 5000 },
    });
    if (result.error) throw result.error;
    if (entries.get(entry.environmentId) !== entry) return;
    entry.records.value = result.data ?? [];
  } catch (err) {
    console.error(err);
  }
}

function acquireEntry(environmentId: number): EnvironmentHistoryEntry {
  const existing = entries.get(environmentId);
  if (existing) {
    existing.consumers += 1;
    return existing;
  }
  const entry = createEntry(environmentId);
  entries.set(environmentId, entry);
  entry.consumers = 1;
  void loadHistory(entry);
  if (typeof window !== 'undefined') {
    entry.pollTimer = window.setInterval(() => {
      void loadHistory(entry);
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
 * Owns persisted environment history and minute polling. Consumers for the same
 * environment share one fetch and one polling timer.
 */
export function useEnvironmentHistoryData(
  environmentId: MaybeRefOrGetter<number | null>,
) {
  const current = shallowRef<EnvironmentHistoryEntry | null>(null);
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

  const records = computed<EnvironmentHistoryPublic[]>(
    () => current.value?.records.value ?? [],
  );
  const recordsNewestFirst = computed<EnvironmentHistoryPublic[]>(
    () => current.value?.recordsNewestFirst.value ?? [],
  );

  async function refresh(): Promise<void> {
    const entry = current.value;
    if (!entry) return;
    await loadHistory(entry);
  }

  return { records, recordsNewestFirst, refresh };
}
