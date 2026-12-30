import { computed, toValue, type MaybeRefOrGetter } from 'vue';
import type {
  ActiveTargets,
  EnvironmentStageSchedulePublic,
} from '@/api/types.gen';
import {
  useDashboardLive,
  type DashboardTopic,
} from '@/composables/useDashboardLive';

/** Subscribes to an environment's active schedule topic and exposes its targets. */
export function useScheduleTargets(
  environmentId: MaybeRefOrGetter<number | null>,
) {
  const topics = computed<DashboardTopic[]>(() => {
    const id = toValue(environmentId);
    return id == null ? [] : [`schedule:${id}`];
  });

  const { schedules, errors } = useDashboardLive(topics);

  const schedule = computed<EnvironmentStageSchedulePublic | null>(() => {
    const id = toValue(environmentId);
    if (id == null) return null;
    return schedules.value.get(id) ?? null;
  });

  const activeTargets = computed<ActiveTargets | null>(
    () => schedule.value?.active ?? null,
  );

  const scheduleError = computed<string | null>(() => {
    const id = toValue(environmentId);
    if (id == null) return null;
    return errors.value[`schedule:${id}`] ?? null;
  });

  return { schedule, activeTargets, scheduleError };
}
