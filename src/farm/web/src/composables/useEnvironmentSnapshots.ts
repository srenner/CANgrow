import { computed, onBeforeUnmount, onMounted, ref, toValue, watch, type MaybeRefOrGetter } from 'vue';
import type { EnvironmentSnapshot } from '@/api/types.gen';
import { Live as LiveService } from '@/api/sdk.gen';

export const DEFAULT_SNAPSHOT_POLL_INTERVAL_MS = 3000;

export interface UseEnvironmentSnapshotsOptions {
    intervalMs?: MaybeRefOrGetter<number>;
    pauseWhenHidden?: boolean;
}

/**
 * Fetches the latest reading for every environment and polls for updates.
 */
export function useEnvironmentSnapshots(options: UseEnvironmentSnapshotsOptions = {}) {
    const intervalMs = computed(() =>
        Math.max(toValue(options.intervalMs ?? DEFAULT_SNAPSHOT_POLL_INTERVAL_MS), 250)
    );
    const pauseWhenHidden = options.pauseWhenHidden ?? true;

    const snapshots = ref<Map<number, EnvironmentSnapshot>>(new Map());
    const loading = ref(false);
    const error = ref<string | null>(null);

    let timer: ReturnType<typeof setInterval> | null = null;
    let inFlight = false;

    async function refresh() {
        if (inFlight) return;
        inFlight = true;
        loading.value = true;
        try {
            const { data } = await LiveService.getLiveEnvironmentSnapshots();
            if (data) {
                snapshots.value = new Map(data.map((snapshot) => [snapshot.environment_id, snapshot]));
            }
            error.value = null;
        }
        catch (err) {
            error.value = err instanceof Error ? err.message : 'Failed to load live readings';
        }
        finally {
            inFlight = false;
            loading.value = false;
        }
    }

    function schedule() {
        stop();
        timer = setInterval(() => {
            void refresh();
        }, intervalMs.value);
    }

    function start() {
        if (timer) return;
        if (pauseWhenHidden && document.hidden) return;
        void refresh();
        schedule();
    }

    function stop() {
        if (timer === null) return;
        clearInterval(timer);
        timer = null;
    }

    function handleVisibilityChange() {
        if (document.hidden) stop();
        else start();
    }

    watch(intervalMs, () => {
        if (timer) schedule();
    });

    onMounted(() => {
        document.addEventListener('visibilitychange', handleVisibilityChange);
        start();
    });

    onBeforeUnmount(() => {
        document.removeEventListener('visibilitychange', handleVisibilityChange);
        stop();
    });

    return { snapshots, loading, error, intervalMs, refresh, start, stop };
}
