import { computed, onBeforeUnmount, ref, toValue, watch, type MaybeRefOrGetter, type Ref } from 'vue';
import type { EnvironmentHistoryPublic } from '@/api/types.gen';
import { Live as LiveService } from '@/api/sdk.gen';
import { apiErrorMessage } from '@/util/apiError';
import { recordJsonBytes, recordTextBytes } from '@/composables/useDataRate';
import { useLiveCache } from '@/composables/useLiveCache';
import { API_WS_BASE } from '@/util/apiBase';

const LIVE_WINDOW_MS = 15 * 60 * 1000;

interface EnvironmentFeed {
  cache: ReturnType<typeof useLiveCache<EnvironmentHistoryPublic>>;
  latest: Ref<EnvironmentHistoryPublic | null>;
  error: Ref<string | null>;
  socket: WebSocket | null;
  consumers: number;
}

const feeds = new Map<number, EnvironmentFeed>();

function closeFeed(feed: EnvironmentFeed): void {
  feed.socket?.close();
  feed.socket = null;
}

function openFeed(id: number): EnvironmentFeed {
  const cache = useLiveCache<EnvironmentHistoryPublic>(
    (reading) => reading.temperature ?? 0,
    (reading) => reading.datetime,
    LIVE_WINDOW_MS,
  );
  const latest = ref<EnvironmentHistoryPublic | null>(null);
  const error = ref<string | null>(null);
  const feed: EnvironmentFeed = {
    cache,
    latest,
    error,
    socket: null,
    consumers: 0,
  };
  feeds.set(id, feed);

  const socket = new WebSocket(`${API_WS_BASE}/live/ws/environment-history/${id}`);
  feed.socket = socket;
  socket.onmessage = (event) => {
    if (feeds.get(id) !== feed) return;
    recordTextBytes(event.data);
    const reading = JSON.parse(event.data) as EnvironmentHistoryPublic;
    latest.value = reading;
    cache.add(reading);
  };
  socket.onerror = (socketError) => {
    console.error('Environment live WebSocket error:', socketError);
  };

  void (async () => {
    try {
      const result = await LiveService.getLiveEnvironmentHistoryByGroupLiveEnvironmentHistoryEnvironmentIdGet({
        path: { environmentId: id },
      });
      if (feeds.get(id) !== feed) return;
      if (result.error) throw result.error;
      recordJsonBytes(result.data ?? []);
      const records = result.data ?? [];
      records.forEach((record) => cache.add(record));
      const last = records[records.length - 1];
      if (last && !latest.value) latest.value = last;
    } catch (err) {
      if (feeds.get(id) !== feed) return;
      error.value = apiErrorMessage(err, 'Unable to load live environment readings.');
      console.error(err);
    }
  })();

  return feed;
}

function acquireFeed(id: number): EnvironmentFeed {
  const existing = feeds.get(id);
  if (existing) {
    existing.consumers += 1;
    return existing;
  }
  const feed = openFeed(id);
  feed.consumers = 1;
  return feed;
}

function releaseFeed(id: number): void {
  const feed = feeds.get(id);
  if (!feed) return;
  feed.consumers -= 1;
  if (feed.consumers > 0) return;
  closeFeed(feed);
  feeds.delete(id);
}

/**
 * Owns the shared live reading cache, history bootstrap, and WebSocket for one
 * environment. Multiple consumers of the same environment share one socket;
 * the socket closes when the last consumer releases it.
 */
export function useEnvironmentLiveFeed(environmentId: MaybeRefOrGetter<number | null>) {
  const current = ref<EnvironmentFeed | null>(null);
  let heldId: number | null = null;

  function releaseHeld(): void {
    if (heldId == null) return;
    releaseFeed(heldId);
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
      current.value = acquireFeed(id);
    },
    { immediate: true },
  );

  onBeforeUnmount(() => {
    releaseHeld();
  });

  return {
    items: computed(() => current.value?.cache.items ?? []),
    latest: computed(() => current.value?.latest ?? null),
    error: computed(() => current.value?.error ?? null),
  };
}
