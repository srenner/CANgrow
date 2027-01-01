import { computed, onBeforeUnmount, ref, toValue, watch, type MaybeRefOrGetter, type Ref } from 'vue';
import type { PlantLiveReading as ApiPlantLiveReading } from '@/api/types.gen';
import type { PlantLiveReading } from '@/util/plantReadings';
import { Live as LiveService } from '@/api/sdk.gen';
import { apiErrorMessage } from '@/util/apiError';
import { recordTextBytes } from '@/composables/useDataRate';
import { useLiveCache } from '@/composables/useLiveCache';
import { API_WS_BASE } from '@/util/apiBase';

const LIVE_WINDOW_MS = 15 * 60 * 1000;

function toPlantLiveReading(reading: ApiPlantLiveReading): PlantLiveReading {
  const extra = reading as ApiPlantLiveReading & {
    soil_moisture_percent?: number | null;
    flow_stalled?: boolean;
  };
  return {
    ...reading,
    soil_moisture_percent: extra.soil_moisture_percent ?? null,
    sensor_fault: reading.sensor_fault ?? false,
    flow_stalled: extra.flow_stalled ?? false,
  };
}

interface PlantFeed {
  cache: ReturnType<typeof useLiveCache<PlantLiveReading>>;
  latest: Ref<PlantLiveReading | null>;
  error: Ref<string | null>;
  socket: WebSocket | null;
  consumers: number;
}

const feeds = new Map<number, PlantFeed>();

function closeFeed(feed: PlantFeed): void {
  feed.socket?.close();
  feed.socket = null;
}

function openFeed(plantId: number): PlantFeed {
  const cache = useLiveCache<PlantLiveReading>(
    (reading) => reading.soil_moisture_percent ?? 0,
    (reading) => reading.datetime,
    LIVE_WINDOW_MS,
  );
  const latest = ref<PlantLiveReading | null>(null);
  const error = ref<string | null>(null);
  const feed: PlantFeed = {
    cache,
    latest,
    error,
    socket: null,
    consumers: 0,
  };
  feeds.set(plantId, feed);

  const socket = new WebSocket(`${API_WS_BASE}/live/ws/plant-history/${plantId}`);
  feed.socket = socket;
  socket.onmessage = (event) => {
    if (feeds.get(plantId) !== feed) return;
    recordTextBytes(event.data);
    const reading = JSON.parse(event.data) as PlantLiveReading;
    latest.value = reading;
    cache.add(reading);
  };
  socket.onerror = (socketError) => {
    console.error('Plant live WebSocket error:', socketError);
  };

  void (async () => {
    try {
      const result = await LiveService.getLivePlantHistoryByPlant({
        path: { plantId },
      });
      if (feeds.get(plantId) !== feed) return;
      if (result.error) throw result.error;
      const records = (result.data ?? []).map(toPlantLiveReading);
      records.forEach((record) => cache.add(record));
      const last = records[records.length - 1];
      if (last && !latest.value) latest.value = last;
    } catch (err) {
      if (feeds.get(plantId) !== feed) return;
      error.value = apiErrorMessage(err, 'Unable to load live plant readings.');
      console.error(err);
    }
  })();

  return feed;
}

function acquireFeed(id: number): PlantFeed {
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
 * plant. Multiple consumers of the same plant share one socket; the socket
 * closes when the last consumer releases it.
 */
export function usePlantLiveFeed(plantId: MaybeRefOrGetter<number | null>) {
  const current = ref<PlantFeed | null>(null);
  let heldId: number | null = null;

  function releaseHeld(): void {
    if (heldId == null) return;
    releaseFeed(heldId);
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
