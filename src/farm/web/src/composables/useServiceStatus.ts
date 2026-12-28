import { onBeforeUnmount, onMounted, ref } from 'vue';
import type { SystemStatusPublic } from '@/api/types.gen';
import { System as SystemService } from '@/api/sdk.gen';
import { apiErrorMessage } from '@/util/apiError';

export const DEFAULT_SERVICE_STATUS_POLL_INTERVAL_MS = 3000;

/** Polls the Farm API for CAN service liveness and its active transport mode. */
export function useServiceStatus(
  intervalMs: number = DEFAULT_SERVICE_STATUS_POLL_INTERVAL_MS,
) {
  const status = ref<SystemStatusPublic | null>(null);
  const error = ref<string | null>(null);
  const loading = ref(false);

  let timer: ReturnType<typeof setInterval> | null = null;
  let inFlight = false;

  async function refresh(): Promise<void> {
    if (inFlight) return;
    inFlight = true;
    loading.value = true;
    try {
      const { data, error: requestError } = await SystemService.getSystemStatus();
      if (requestError) throw requestError;
      status.value = data ?? null;
      error.value = null;
    } catch (err) {
      status.value = null;
      error.value = apiErrorMessage(err, 'Failed to load farm service status');
    } finally {
      inFlight = false;
      loading.value = false;
    }
  }

  onMounted(() => {
    void refresh();
    timer = setInterval(() => {
      void refresh();
    }, intervalMs);
  });

  onBeforeUnmount(() => {
    if (timer !== null) {
      clearInterval(timer);
      timer = null;
    }
  });

  return { status, error, loading, refresh };
}
