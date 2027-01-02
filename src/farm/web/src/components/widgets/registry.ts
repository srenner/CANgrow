import type { Component } from 'vue';
import ActiveCropsBody from '@/components/widgets/kinds/active-crops/Body.vue';
import ActiveCropsStatus from '@/components/widgets/kinds/active-crops/Status.vue';
import EnvironmentBody from '@/components/widgets/kinds/environment/Body.vue';
import EnvironmentStatus from '@/components/widgets/kinds/environment/Status.vue';
import EnvironmentLiveSensorsBody from '@/components/widgets/kinds/environment-live-sensors/Body.vue';
import EnvironmentLiveSensorsStatus from '@/components/widgets/kinds/environment-live-sensors/Status.vue';
import EnvironmentHistoryBody from '@/components/widgets/kinds/environment-history/Body.vue';
import EnvironmentHistoryStatus from '@/components/widgets/kinds/environment-history/Status.vue';
import CanBusBody from '@/components/widgets/kinds/can-bus/Body.vue';
import CanBusStatus from '@/components/widgets/kinds/can-bus/Status.vue';
import NodeMapBody from '@/components/widgets/kinds/node-map/Body.vue';
import NodeMapStatusView from '@/components/widgets/kinds/node-map/Status.vue';
import NodeBody from '@/components/widgets/kinds/node/Body.vue';
import NodeStatus from '@/components/widgets/kinds/node/Status.vue';
import FirmwareBody from '@/components/widgets/kinds/firmware/Body.vue';
import FirmwareStatus from '@/components/widgets/kinds/firmware/Status.vue';
import PlantSummaryBody from '@/components/widgets/kinds/plant-summary/Body.vue';
import PlantSummaryStatus from '@/components/widgets/kinds/plant-summary/Status.vue';
import PlantHistoryBody from '@/components/widgets/kinds/plant-history/Body.vue';
import PlantHistoryStatus from '@/components/widgets/kinds/plant-history/Status.vue';
import type { WidgetInstance, WidgetKind } from '@/components/widgets/types';

export interface WidgetDefinition {
  status: Component;
  body: Component;
}

export const WIDGET_DEFINITIONS: Record<WidgetKind, WidgetDefinition> = {
  environment: { status: EnvironmentStatus, body: EnvironmentBody },
  'environment-live-sensors': {
    status: EnvironmentLiveSensorsStatus,
    body: EnvironmentLiveSensorsBody,
  },
  'environment-history': {
    status: EnvironmentHistoryStatus,
    body: EnvironmentHistoryBody,
  },
  'can-bus': { status: CanBusStatus, body: CanBusBody },
  'node-map': { status: NodeMapStatusView, body: NodeMapBody },
  'active-crops': { status: ActiveCropsStatus, body: ActiveCropsBody },
  node: { status: NodeStatus, body: NodeBody },
  firmware: { status: FirmwareStatus, body: FirmwareBody },
  'plant-summary': {
    status: PlantSummaryStatus,
    body: PlantSummaryBody,
  },
  'plant-history': {
    status: PlantHistoryStatus,
    body: PlantHistoryBody,
  },
};

export function definitionFor(widget: WidgetInstance): WidgetDefinition {
  return WIDGET_DEFINITIONS[widget.kind];
}
