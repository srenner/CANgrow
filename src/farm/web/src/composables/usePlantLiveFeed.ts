import { onBeforeUnmount, ref, toValue, watch, type MaybeRefOrGetter } from 'vue';
import type { PlantLiveReading as ApiPlantLiveReading } from '@/api/types.gen';
import type { PlantLiveReading } from '@/util/plantReadings';
import { Live as LiveService } from '@/api/sdk.gen';
import { apiErrorMessage } from '@/util/apiError';
import { recordJsonBytes, recordTextBytes } from '@/composables/useDataRate';
import { useLiveCache } from '@/composables/useLiveCache';
import { API_WS_BASE } from '@/util/apiBase';

const LIVE_WINDOW_MS = 15 * 60 * 1000;

function toPlantLiveReading(reading: ApiPlantLiveReading): PlantLiveReading {
  const extra = reading as ApiPlantLiveReading & {
    soil_moisture_percent?: number | null;
  };
  return {
    ...reading,
    soil_moisture_percent: extra.soil_moisture_percent ?? null,
    sensor_fault: reading.sensor_fault ?? false,
  };
}

/** Owns one plant's live reading cache, history bootstrap, and WebSocket. */
export function usePlantLiveFeed(plantId: MaybeRefOrGetter<number | null>) {
  const cache = useLiveCache<PlantLiveReading>(
    (reading) => reading.soil_moisture_percent ?? 0,
    (reading) => reading.datetime,
    LIVE_WINDOW_MS,
  );
  const latest = ref<PlantLiveReading | null>(null);
  const error = ref<string | null>(null);
  let socket: WebSocket | null = null;
  let activeId: number | null = null;

  function disconnect(): void {
    socket?.close();
    socket = null;
  }

  async function connect(id: number): Promise<void> {
    disconnect();
    activeId = id;
    cache.clear();
    latest.value = null;
    error.value = null;

    socket = new WebSocket(`${API_WS_BASE}/live/ws/plant-history/${id}`);
    socket.onmessage = (event) => {
      if (activeId !== id) return;
      recordTextBytes(event.data);
      const reading = JSON.parse(event.data) as PlantLiveReading;
      latest.value = reading;
      cache.add(reading);
    };
    socket.onerror = (socketError) => {
      console.error('Plant live WebSocket error:', socketError);
    };

    try {
      const result = await LiveService.getLivePlantHistoryByPlant({
        path: { plantId: id },
      });
      if (activeId !== id) return;
      if (result.error) throw result.error;
      recordJsonBytes(result.data ?? []);
      const records = (result.data ?? []).map(toPlantLiveReading);
      records.forEach((record) => cache.add(record));
      const last = records[records.length - 1];
      if (last && !latest.value) latest.value = last;
    } catch (err) {
      if (activeId !== id) return;
      error.value = apiErrorMessage(err, 'Unable to load live plant readings.');
      console.error(err);
    }
  }

  watch(
    () => toValue(plantId),
    (id) => {
      if (id == null) {
        activeId = null;
        disconnect();
        cache.clear();
        latest.value = null;
        error.value = null;
        return;
      }
      void connect(id);
    },
    { immediate: true },
  );

  onBeforeUnmount(() => {
    activeId = null;
    disconnect();
  });

  return { items: cache.items, latest, error };
}
