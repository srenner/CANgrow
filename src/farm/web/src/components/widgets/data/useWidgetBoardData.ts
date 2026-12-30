import { computed, type ComputedRef } from 'vue';
import type { ActiveTargets } from '@/api/types.gen';
import type { DashboardTopic } from '@/composables/useDashboardLive';
import { useDashboardLive } from '@/composables/useDashboardLive';
import { useEnvironmentLiveCharts } from '@/composables/useEnvironmentLiveCharts';
import { usePlantHistoryData } from '@/composables/usePlantHistoryData';
import { usePlantLiveCharts } from '@/composables/usePlantLiveCharts';
import type { WidgetState } from '@/composables/useWidgetLayout';
import {
  definitionFor,
  type WidgetDataContext,
  type WidgetResource,
} from '@/components/widgets/registry';
import type { WidgetInstance } from '@/components/widgets/types';

interface ResourceSummary {
  topics: DashboardTopic[];
  environmentHistoryIds: number[];
  plantStreams: { plantId: number; environmentId: number | null }[];
  plantRecords: { plantId: number; cropId: number | null }[];
}

function summarizeResources(
  widgets: readonly WidgetInstance[],
  stateFor: (widget: WidgetInstance) => WidgetState,
): ResourceSummary {
  const topics = new Set<DashboardTopic>();
  const environmentHistoryIds = new Set<number>();
  const plantStreams: { plantId: number; environmentId: number | null }[] = [];
  const plantStreamKeys = new Set<string>();
  const plantRecords: { plantId: number; cropId: number | null }[] = [];
  const plantRecordKeys = new Set<string>();

  function collect(resource: WidgetResource): void {
    if (resource.type === 'topic') {
      topics.add(resource.topic);
    } else if (resource.type === 'environment-history') {
      environmentHistoryIds.add(resource.environmentId);
    } else if (resource.type === 'plant-history') {
      const key = `${resource.plantId}:${resource.environmentId ?? ''}`;
      if (!plantStreamKeys.has(key)) {
        plantStreamKeys.add(key);
        plantStreams.push({
          plantId: resource.plantId,
          environmentId: resource.environmentId,
        });
      }
    } else if (resource.type === 'plant-records') {
      const key = `${resource.plantId}:${resource.cropId ?? ''}`;
      if (!plantRecordKeys.has(key)) {
        plantRecordKeys.add(key);
        plantRecords.push({ plantId: resource.plantId, cropId: resource.cropId });
      }
    }
  }

  for (const widget of widgets) {
    const state = stateFor(widget);
    if (state === 'dismissed') continue;
    const def = definitionFor(widget);
    for (const resource of def.statusResources(widget)) collect(resource);
    if (state === 'full') {
      for (const resource of def.fullResources(widget)) collect(resource);
    }
  }

  return {
    topics: Array.from(topics),
    environmentHistoryIds: Array.from(environmentHistoryIds),
    plantStreams,
    plantRecords,
  };
}

/**
 * Container-owned data layer for a widget board. It computes the required
 * resources from the detected widgets and their current states, subscribes
 * through the shared connections, and builds the per-widget data props.
 */
export function useWidgetBoardData(
  widgets: () => readonly WidgetInstance[],
  stateFor: (widget: WidgetInstance) => WidgetState,
) {
  const resources = computed(() => summarizeResources(widgets(), stateFor));

  const topics = computed<DashboardTopic[]>(() => resources.value.topics);
  const dashboard = useDashboardLive(topics);
  const { schedules } = dashboard;

  function activeTargetsFor(
    environmentId: ComputedRef<number | null>,
  ): ComputedRef<ActiveTargets | null> {
    return computed(() => {
      const id = environmentId.value;
      if (id == null) return null;
      return schedules.value.get(id)?.active ?? null;
    });
  }

  const environmentChartId = computed<number | null>(
    () => resources.value.environmentHistoryIds[0] ?? null,
  );
  const environmentCharts = useEnvironmentLiveCharts(
    environmentChartId,
    activeTargetsFor(environmentChartId),
  );

  const plantStream = computed(() => resources.value.plantStreams[0] ?? null);
  const plantId = computed(() => plantStream.value?.plantId ?? null);
  const plantEnvironmentId = computed(
    () => plantStream.value?.environmentId ?? null,
  );
  const plantCharts = usePlantLiveCharts(
    plantId,
    plantEnvironmentId,
    activeTargetsFor(plantEnvironmentId),
  );

  const plantHistoryTarget = computed(
    () => resources.value.plantRecords[0] ?? null,
  );
  const plantHistory = usePlantHistoryData(
    computed(() => plantHistoryTarget.value?.plantId ?? null),
    computed(() => plantHistoryTarget.value?.cropId ?? null),
  );

  const ctx: WidgetDataContext = {
    dashboard,
    environmentCharts,
    plantCharts,
    plantHistory,
  };

  function statusDataFor(widget: WidgetInstance): unknown {
    return definitionFor(widget).statusData(widget, ctx);
  }

  function fullDataFor(widget: WidgetInstance): unknown {
    return definitionFor(widget).fullData(widget, ctx);
  }

  function refresh(): void {
    dashboard.refreshTopics(topics.value);
  }

  return { statusDataFor, fullDataFor, refresh };
}
