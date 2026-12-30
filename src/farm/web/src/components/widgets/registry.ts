import type { Component } from 'vue';
import type { useDashboardLive, DashboardTopic } from '@/composables/useDashboardLive';
import type { useEnvironmentLiveCharts } from '@/composables/useEnvironmentLiveCharts';
import type { usePlantHistoryData } from '@/composables/usePlantHistoryData';
import type { usePlantLiveCharts } from '@/composables/usePlantLiveCharts';
import type {
  CanBusFullData,
  CanBusStatusData,
  EnvironmentFullData,
  EnvironmentLiveSensorsFullData,
  EnvironmentLiveSensorsStatusData,
  EnvironmentStatusData,
  FirmwareData,
  NodeFullData,
  NodeStatusData,
  PlantHistoryFullData,
  PlantHistoryStatusData,
  PlantLiveSensorsFullData,
  PlantLiveSensorsStatusData,
  PlantSummaryFullData,
  PlantSummaryStatusData,
  TargetRange,
} from '@/components/widgets/data/types';
import EnvironmentBody from '@/components/widgets/kinds/environment/Body.vue';
import EnvironmentStatus from '@/components/widgets/kinds/environment/Status.vue';
import EnvironmentLiveSensorsBody from '@/components/widgets/kinds/environment-live-sensors/Body.vue';
import EnvironmentLiveSensorsStatus from '@/components/widgets/kinds/environment-live-sensors/Status.vue';
import CanBusBody from '@/components/widgets/kinds/can-bus/Body.vue';
import CanBusStatus from '@/components/widgets/kinds/can-bus/Status.vue';
import NodeBody from '@/components/widgets/kinds/node/Body.vue';
import NodeStatus from '@/components/widgets/kinds/node/Status.vue';
import FirmwareBody from '@/components/widgets/kinds/firmware/Body.vue';
import FirmwareStatus from '@/components/widgets/kinds/firmware/Status.vue';
import PlantSummaryBody from '@/components/widgets/kinds/plant-summary/Body.vue';
import PlantSummaryStatus from '@/components/widgets/kinds/plant-summary/Status.vue';
import PlantLiveSensorsBody from '@/components/widgets/kinds/plant-live-sensors/Body.vue';
import PlantLiveSensorsStatus from '@/components/widgets/kinds/plant-live-sensors/Status.vue';
import PlantHistoryBody from '@/components/widgets/kinds/plant-history/Body.vue';
import PlantHistoryStatus from '@/components/widgets/kinds/plant-history/Status.vue';
import type {
  EnvironmentLiveSensorsWidget,
  EnvironmentWidget,
  NodeWidget,
  PlantHistoryWidget,
  PlantLiveSensorsWidget,
  PlantSummaryWidget,
  WidgetInstance,
  WidgetKind,
} from '@/components/widgets/types';
import { buildEnvironmentContents } from '@/util/environmentContents';
import { canBusUnavailableMessage } from '@/util/canBus';

export type DashboardLive = ReturnType<typeof useDashboardLive>;
export type EnvironmentCharts = ReturnType<typeof useEnvironmentLiveCharts>;
export type PlantCharts = ReturnType<typeof usePlantLiveCharts>;
export type PlantHistoryState = ReturnType<typeof usePlantHistoryData>;

export interface WidgetDataContext {
  dashboard: DashboardLive;
  environmentCharts: EnvironmentCharts;
  plantCharts: PlantCharts;
  plantHistory: PlantHistoryState;
}

export type WidgetResource =
  | { type: 'topic'; topic: DashboardTopic }
  | { type: 'environment-history'; environmentId: number }
  | { type: 'plant-history'; plantId: number; environmentId: number | null }
  | { type: 'plant-records'; plantId: number; cropId: number | null };

export interface WidgetDefinition {
  status: Component;
  body: Component;
  /** Resources needed whenever the widget is visible (status or full). */
  statusResources: (widget: WidgetInstance) => WidgetResource[];
  /** Extra resources needed only when the widget is expanded to full. */
  fullResources: (widget: WidgetInstance) => WidgetResource[];
  statusData: (widget: WidgetInstance, ctx: WidgetDataContext) => unknown;
  fullData: (widget: WidgetInstance, ctx: WidgetDataContext) => unknown;
}

function topic(t: DashboardTopic): WidgetResource {
  return { type: 'topic', topic: t };
}

function expectedRange(
  target: number | null | undefined,
  tolerance: number | null | undefined,
): TargetRange | null {
  if (target == null || tolerance == null) return null;
  return { min: target - tolerance, max: target + tolerance };
}

function notEnvironment(widget: WidgetInstance): EnvironmentWidget {
  return widget as EnvironmentWidget;
}

const environmentDef: WidgetDefinition = {
  status: EnvironmentStatus,
  body: EnvironmentBody,
  statusResources: () => [
    topic('snapshots'),
    topic('nodes'),
    topic('crops'),
    topic('plants'),
  ],
  fullResources: (widget) => [
    topic('plant-snapshots'),
    topic(`schedule:${notEnvironment(widget).environment.id}`),
  ],
  statusData: (w, ctx): EnvironmentStatusData => {
    const widget = notEnvironment(w);
    const { snapshots, nodes, crops, plants, errors } = ctx.dashboard;
    const snapshot = snapshots.value.get(widget.environment.id) ?? null;
    const node =
      widget.environment.node_id == null
        ? null
        : (nodes.value?.find((item) => item.id === widget.environment.node_id) ?? null);
    const contents = buildEnvironmentContents(
      [widget.environment],
      crops.value ?? [],
      plants.value ?? [],
    );
    return {
      environment: widget.environment,
      snapshot,
      node,
      plantCount: contents.get(widget.environment.id)?.plants.length ?? 0,
      liveError: errors.value.snapshots ?? errors.value.nodes ?? null,
    };
  },
  fullData: (w, ctx): EnvironmentFullData => {
    const widget = notEnvironment(w);
    const { crops, plants, nodes, plantSnapshots, schedules, errors } = ctx.dashboard;
    const environmentId = widget.environment.id;
    const contents = buildEnvironmentContents(
      [widget.environment],
      crops.value ?? [],
      plants.value ?? [],
    );
    return {
      environment: widget.environment,
      plants: contents.get(environmentId)?.plants ?? [],
      nodes: nodes.value ?? [],
      plantSnapshots: plantSnapshots.value,
      schedule: schedules.value.get(environmentId) ?? null,
      fullError:
        errors.value.crops ??
        errors.value.plants ??
        errors.value.nodes ??
        errors.value['plant-snapshots'] ??
        errors.value[`schedule:${environmentId}`] ??
        null,
    };
  },
};

function asEnvironmentLive(widget: WidgetInstance): EnvironmentLiveSensorsWidget {
  return widget as EnvironmentLiveSensorsWidget;
}

const environmentLiveSensorsDef: WidgetDefinition = {
  status: EnvironmentLiveSensorsStatus,
  body: EnvironmentLiveSensorsBody,
  statusResources: () => [topic('snapshots')],
  fullResources: (widget) => {
    const envId = asEnvironmentLive(widget).environmentId;
    return [
      { type: 'environment-history', environmentId: envId },
      topic(`schedule:${envId}`),
    ];
  },
  statusData: (w, ctx): EnvironmentLiveSensorsStatusData => {
    const widget = asEnvironmentLive(w);
    const snapshot = ctx.dashboard.snapshots.value.get(widget.environmentId);
    return {
      temperature: snapshot?.temperature ?? null,
      humidity: snapshot?.humidity ?? null,
    };
  },
  fullData: (_w, ctx): EnvironmentLiveSensorsFullData => {
    const charts = ctx.environmentCharts;
    return {
      temperatureChartData: charts.temperatureChartData.value,
      temperatureSeries: charts.temperatureChartSeries,
      temperatureBands: charts.relayBands.value,
      temperatureValueBands: charts.temperatureValueBands.value,
      humidityChartData: charts.humidityChartData.value,
      humiditySeries: charts.humidityChartSeries,
      humidityValueBands: charts.humidityValueBands.value,
      xRange: charts.xRange.value,
    };
  },
};

function canBusStatusData(ctx: WidgetDataContext): CanBusStatusData {
  const { nodes, systemStatus, canSummary, canFramesPaused, errors } = ctx.dashboard;
  const systemStatusError = errors.value['system-status'] ?? null;
  return {
    nodes: nodes.value,
    systemStatus: systemStatus.value,
    systemStatusError,
    nodesError: errors.value.nodes ?? null,
    summary: canSummary.value,
    paused: canFramesPaused.value,
    unavailableMessage: canBusUnavailableMessage(systemStatus.value, systemStatusError),
    summaryError: errors.value['can-summary'] ?? null,
  };
}

const canBusDef: WidgetDefinition = {
  status: CanBusStatus,
  body: CanBusBody,
  statusResources: () => [
    topic('system-status'),
    topic('can-summary'),
    topic('nodes'),
  ],
  fullResources: () => [
    topic('can-frames'),
    topic('environments'),
    topic('plants'),
    topic('crops'),
  ],
  statusData: (_w, ctx): CanBusStatusData => canBusStatusData(ctx),
  fullData: (_w, ctx): CanBusFullData => {
    const { canFrames, environments, plants, crops, refreshTopics, toggleCanFramesPaused, clearCanFrames } =
      ctx.dashboard;
    return {
      ...canBusStatusData(ctx),
      frames: canFrames.value,
      environments: environments.value ?? [],
      plants: plants.value ?? [],
      crops: crops.value ?? [],
      refreshTopics,
      togglePause: toggleCanFramesPaused,
      clearFrames: clearCanFrames,
    };
  },
};

function asNode(widget: WidgetInstance): NodeWidget {
  return widget as NodeWidget;
}

function nodeStatusData(widget: NodeWidget, ctx: WidgetDataContext): NodeStatusData {
  const { canNodeStats, errors, systemStatus } = ctx.dashboard;
  const stats =
    widget.node != null ? (canNodeStats.value.get(widget.node.id) ?? null) : null;
  return {
    node: widget.node,
    stats,
    statsError: errors.value['can-node-stats'] ?? null,
    canUnavailable: canBusUnavailableMessage(
      systemStatus.value,
      errors.value['system-status'] ?? null,
    ),
  };
}

function nodeNeedsMetadata(widget: NodeWidget): boolean {
  return (
    widget.environments === undefined ||
    widget.linkedPlant === undefined ||
    widget.linkedEnvironment === undefined ||
    widget.plantLocation === undefined
  );
}

const nodeDef: WidgetDefinition = {
  status: NodeStatus,
  body: NodeBody,
  statusResources: (widget) =>
    asNode(widget).node == null
      ? []
      : [topic('can-node-stats'), topic('system-status')],
  fullResources: (widget) => {
    const nodeWidget = asNode(widget);
    if (nodeWidget.node == null) return [];
    const resources: WidgetResource[] = [topic('can-frames')];
    if (nodeNeedsMetadata(nodeWidget)) {
      resources.push(topic('environments'), topic('plants'), topic('crops'));
    }
    return resources;
  },
  statusData: (w, ctx): NodeStatusData => nodeStatusData(asNode(w), ctx),
  fullData: (w, ctx): NodeFullData => {
    const widget = asNode(w);
    const { environments, plants, crops, canFrames } = ctx.dashboard;
    const envList = widget.environments ?? environments.value ?? [];
    const plantList = plants.value ?? [];
    const linkedPlant =
      widget.linkedPlant !== undefined
        ? widget.linkedPlant
        : widget.node != null
          ? (plantList.find((plant) => plant.node_id === widget.node?.id) ?? null)
          : null;
    const linkedEnvironment =
      widget.linkedEnvironment !== undefined
        ? widget.linkedEnvironment
        : widget.node != null
          ? (envList.find((environment) => environment.node_id === widget.node?.id) ?? null)
          : null;
    const plantLocation =
      widget.plantLocation ??
      (() => {
        if (!linkedPlant) return 'Unplaced';
        if (linkedPlant.crop_id != null) {
          const crop = (crops.value ?? []).find((item) => item.id === linkedPlant.crop_id);
          return crop?.name ? `Crop: ${crop.name}` : 'In a crop';
        }
        if (linkedPlant.environment_id != null) {
          const environment = envList.find((item) => item.id === linkedPlant.environment_id);
          return environment?.name ? `Environment: ${environment.name}` : 'In an environment';
        }
        return 'Unplaced';
      })();
    return {
      ...nodeStatusData(widget, ctx),
      missingNodeMessage: widget.missingNodeMessage,
      linkedPlant,
      linkedEnvironment,
      plantLocation,
      environments: envList,
      plantSortOrder: widget.plantSortOrder ?? plantList.length,
      environmentSortOrder: widget.environmentSortOrder ?? envList.length + 1,
      frames: canFrames.value,
    };
  },
};

const firmwareDef: WidgetDefinition = {
  status: FirmwareStatus,
  body: FirmwareBody,
  statusResources: () => [topic('nodes')],
  fullResources: () => [],
  statusData: (_w, ctx): FirmwareData => ({ nodes: ctx.dashboard.nodes.value ?? [] }),
  fullData: (_w, ctx): FirmwareData => ({ nodes: ctx.dashboard.nodes.value ?? [] }),
};

function asPlantSummary(widget: WidgetInstance): PlantSummaryWidget {
  return widget as PlantSummaryWidget;
}

function plantSummaryStatusData(
  widget: PlantSummaryWidget,
  ctx: WidgetDataContext,
): PlantSummaryStatusData {
  const { plantSnapshots, snapshots } = ctx.dashboard;
  const environment = widget.environment;
  const snapshot = environment ? snapshots.value.get(environment.id) : undefined;
  return {
    reading: plantSnapshots.value.get(widget.plant.id) ?? null,
    environment,
    environmentTemperature: snapshot?.temperature ?? null,
    environmentHumidity: snapshot?.humidity ?? null,
  };
}

const plantSummaryDef: WidgetDefinition = {
  status: PlantSummaryStatus,
  body: PlantSummaryBody,
  statusResources: (w) => {
    const widget = asPlantSummary(w);
    return widget.environment
      ? [topic('plant-snapshots'), topic('snapshots')]
      : [topic('plant-snapshots')];
  },
  fullResources: (w) => {
    const widget = asPlantSummary(w);
    return widget.environment
      ? [topic(`schedule:${widget.environment.id}`)]
      : [];
  },
  statusData: (w, ctx): PlantSummaryStatusData =>
    plantSummaryStatusData(asPlantSummary(w), ctx),
  fullData: (w, ctx): PlantSummaryFullData => {
    const widget = asPlantSummary(w);
    const targets = widget.environment
      ? (ctx.dashboard.schedules.value.get(widget.environment.id)?.active ?? null)
      : null;
    return {
      ...plantSummaryStatusData(widget, ctx),
      plant: widget.plant,
      node: widget.node,
      environmentTemperatureRange: expectedRange(
        targets?.target_temperature,
        targets?.temperature_tolerance,
      ),
      environmentHumidityRange: expectedRange(
        targets?.target_humidity,
        targets?.humidity_tolerance,
      ),
    };
  },
};

function asPlantLive(widget: WidgetInstance): PlantLiveSensorsWidget {
  return widget as PlantLiveSensorsWidget;
}

const plantLiveSensorsDef: WidgetDefinition = {
  status: PlantLiveSensorsStatus,
  body: PlantLiveSensorsBody,
  statusResources: (w) => {
    const widget = asPlantLive(w);
    return widget.environmentId != null
      ? [topic('plant-snapshots'), topic('snapshots')]
      : [topic('plant-snapshots')];
  },
  fullResources: (w) => {
    const widget = asPlantLive(w);
    const resources: WidgetResource[] = [
      {
        type: 'plant-history',
        plantId: widget.plantId,
        environmentId: widget.environmentId,
      },
    ];
    if (widget.environmentId != null) {
      resources.push(topic(`schedule:${widget.environmentId}`));
    }
    return resources;
  },
  statusData: (w, ctx): PlantLiveSensorsStatusData => {
    const widget = asPlantLive(w);
    const { plantSnapshots, snapshots } = ctx.dashboard;
    const plantReading = plantSnapshots.value.get(widget.plantId);
    const snapshot =
      widget.environmentId != null ? snapshots.value.get(widget.environmentId) : undefined;
    return {
      latestEnvironmentTemperature: snapshot?.temperature ?? null,
      latestSoilTemperature: plantReading?.soil_temperature ?? null,
      latestEnvironmentHumidity: snapshot?.humidity ?? null,
      latestSoilMoisture: plantReading?.soil_moisture ?? null,
    };
  },
  fullData: (w, ctx): PlantLiveSensorsFullData => {
    const widget = asPlantLive(w);
    const charts = ctx.plantCharts;
    const items = charts.plantLive.items.value;
    let moistureAxisRanges = widget.soilMoistureRange ?? null;
    if (!moistureAxisRanges) {
      let min = Infinity;
      let max = -Infinity;
      for (const reading of items) {
        if (reading.soil_moisture == null) continue;
        min = Math.min(min, reading.soil_moisture);
        max = Math.max(max, reading.soil_moisture);
      }
      if (Number.isFinite(min) && Number.isFinite(max)) {
        const mid = (min + max) / 2;
        const halfSpan = Math.max((max - min) * 0.7, 100);
        moistureAxisRanges = [mid - halfSpan, mid + halfSpan];
      } else {
        moistureAxisRanges = [200, 2000];
      }
    }
    return {
      temperatureChartData: charts.temperatureChartData.value,
      temperatureSeries: charts.temperatureChartSeries,
      temperatureBands: charts.temperatureRelayBands.value,
      temperatureValueBands: charts.temperatureValueBands.value,
      moistureChartData: charts.moistureChartData.value,
      moistureSeries: charts.moistureChartSeries,
      moistureValueBands: charts.moistureValueBands.value,
      moistureAxisRanges: { right: moistureAxisRanges },
      xRange: charts.xRange.value,
    };
  },
};

function asPlantHistory(widget: WidgetInstance): PlantHistoryWidget {
  return widget as PlantHistoryWidget;
}

const plantHistoryDef: WidgetDefinition = {
  status: PlantHistoryStatus,
  body: PlantHistoryBody,
  statusResources: (w) => {
    const widget = asPlantHistory(w);
    return [
      { type: 'plant-records', plantId: widget.plantId, cropId: widget.cropId },
    ];
  },
  fullResources: () => [],
  statusData: (_w, ctx): PlantHistoryStatusData => ({
    count: ctx.plantHistory.records.value.length,
    stageCount: ctx.plantHistory.stageSummaries.value.length,
  }),
  fullData: (_w, ctx): PlantHistoryFullData => ({
    records: ctx.plantHistory.recordsNewestFirst.value,
    stages: ctx.plantHistory.stageSummaries.value,
  }),
};

export const WIDGET_DEFINITIONS: Record<WidgetKind, WidgetDefinition> = {
  environment: environmentDef,
  'environment-live-sensors': environmentLiveSensorsDef,
  'can-bus': canBusDef,
  node: nodeDef,
  firmware: firmwareDef,
  'plant-summary': plantSummaryDef,
  'plant-live-sensors': plantLiveSensorsDef,
  'plant-history': plantHistoryDef,
};

export function definitionFor(widget: WidgetInstance): WidgetDefinition {
  return WIDGET_DEFINITIONS[widget.kind];
}
