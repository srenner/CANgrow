import {
  onBeforeUnmount,
  onMounted,
  ref,
  toValue,
  watch,
  type MaybeRefOrGetter,
} from 'vue';
import type {
  ActiveTargets,
  EnvironmentStageSchedulePublic,
} from '@/api/types.gen';
import { Environment as EnvironmentService } from '@/api/sdk.gen';
import { recordJsonBytes } from '@/composables/useDataRate';

export const ENVIRONMENT_SCHEDULE_POLL_INTERVAL_MS = 60_000;

/** Loads and refreshes an environment's active stage targets. */
export function useEnvironmentSchedule(environmentId: MaybeRefOrGetter<number | null>) {
  const activeSchedule = ref<EnvironmentStageSchedulePublic | null>(null);
  const activeTargets = ref<ActiveTargets | null>(null);
  let pollTimer: number | undefined;

  async function refresh(): Promise<void> {
    const id = toValue(environmentId);
    if (id == null) {
      activeSchedule.value = null;
      activeTargets.value = null;
      return;
    }
    try {
      const result = await EnvironmentService.getEnvironmentActiveSchedule({
        path: { id },
      });
      if (result.error) throw result.error;
      if (toValue(environmentId) !== id) return;
      recordJsonBytes(result.data ?? null);
      activeSchedule.value = result.data ?? null;
      activeTargets.value = result.data?.active ?? null;
    } catch (err) {
      activeSchedule.value = null;
      activeTargets.value = null;
      console.error(err);
    }
  }

  watch(
    () => toValue(environmentId),
    () => {
      void refresh();
    },
    { immediate: true },
  );

  onMounted(() => {
    pollTimer = window.setInterval(() => {
      void refresh();
    }, ENVIRONMENT_SCHEDULE_POLL_INTERVAL_MS);
  });

  onBeforeUnmount(() => {
    if (pollTimer !== undefined) {
      window.clearInterval(pollTimer);
      pollTimer = undefined;
    }
  });

  return { activeSchedule, activeTargets, refresh };
}
