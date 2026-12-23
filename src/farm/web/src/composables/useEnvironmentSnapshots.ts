import { computed, onBeforeUnmount, onMounted, ref, toValue, watch, type MaybeRefOrGetter } from 'vue';
import type { EnvironmentSnapshot, NodePublic } from '@/api/types.gen';
import { Live as LiveService, Node as NodeService } from '@/api/sdk.gen';
import { apiErrorMessage } from '@/util/apiError';

export const DEFAULT_SNAPSHOT_POLL_INTERVAL_MS = 3000;

export interface UseEnvironmentSnapshotsOptions {
    intervalMs?: MaybeRefOrGetter<number>;
    pauseWhenHidden?: boolean;
}

/**
 * Fetches the latest reading for every environment and the node registry,
 * and polls both for updates.
 */
export function useEnvironmentSnapshots(options: UseEnvironmentSnapshotsOptions = {}) {
    const intervalMs = computed(() =>
        Math.max(toValue(options.intervalMs ?? DEFAULT_SNAPSHOT_POLL_INTERVAL_MS), 250)
    );
    const pauseWhenHidden = options.pauseWhenHidden ?? true;

    const snapshots = ref<Map<number, EnvironmentSnapshot>>(new Map());
    const nodes = ref<NodePublic[]>([]);
    const loading = ref(false);
    const error = ref<string | null>(null);

    let timer: ReturnType<typeof setInterval> | null = null;
    let inFlight = false;

    async function refresh() {
        if (inFlight) return;
        inFlight = true;
        loading.value = true;
        try {
            const [snapshotResult, nodeResult] = await Promise.allSettled([
                LiveService.getLiveEnvironmentSnapshots(),
                NodeService.listNodes(),
            ]);

            const errors: string[] = [];

            if (snapshotResult.status === 'fulfilled') {
                const { data, error: requestError } = snapshotResult.value;
                if (requestError) {
                    errors.push(apiErrorMessage(requestError, 'Failed to load live readings'));
                } else if (data) {
                    snapshots.value = new Map(data.map((snapshot) => [snapshot.environment_id, snapshot]));
                }
            } else {
                errors.push(apiErrorMessage(snapshotResult.reason, 'Failed to load live readings'));
            }

            if (nodeResult.status === 'fulfilled') {
                const { data, error: requestError } = nodeResult.value;
                if (requestError) {
                    errors.push(apiErrorMessage(requestError, 'Failed to load nodes'));
                } else if (data) {
                    nodes.value = data;
                }
            } else {
                errors.push(apiErrorMessage(nodeResult.reason, 'Failed to load nodes'));
            }

            error.value = errors.length ? errors.join('; ') : null;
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

    return { snapshots, nodes, loading, error, intervalMs, refresh, start, stop };
}
