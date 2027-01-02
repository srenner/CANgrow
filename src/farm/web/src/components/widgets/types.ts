import type { RouteLocationRaw } from 'vue-router';
import type { EnvironmentPublic, NodePublic, PlantPublic } from '@/api/types.gen';
import type { WidgetState } from '@/composables/useWidgetLayout';

export interface WidgetPrimaryLink {
  to: RouteLocationRaw;
  /** Optional visible text shown beside the icon; icon-only when omitted. */
  label?: string;
  /** Accessible name/tooltip; defaults to `label` or the widget title. */
  ariaLabel?: string;
}

export interface BoardWidget {
  id: string;
  kind: string;
  title: string;
  defaultState: WidgetState;
  /** Navigation target rendered as a link in the widget shell. */
  primaryLink?: WidgetPrimaryLink;
}

export interface EnvironmentWidget extends BoardWidget {
  kind: 'environment';
  environment: EnvironmentPublic;
}

export interface EnvironmentLiveSensorsWidget extends BoardWidget {
  kind: 'environment-live-sensors';
  environmentId: number;
}

export interface CanBusWidget extends BoardWidget {
  kind: 'can-bus';
}

export interface NodeMapWidget extends BoardWidget {
  kind: 'node-map';
}

export interface ActiveCropsWidget extends BoardWidget {
  kind: 'active-crops';
}

export interface NodeWidget extends BoardWidget {
  kind: 'node';
  node: NodePublic | null;
  missingNodeMessage?: string;
  linkedPlant?: PlantPublic | null;
  linkedEnvironment?: EnvironmentPublic | null;
  plantLocation?: string;
  environments?: EnvironmentPublic[];
  plantSortOrder?: number;
  environmentSortOrder?: number;
}

export interface FirmwareWidget extends BoardWidget {
  kind: 'firmware';
}

export interface PlantSummaryWidget extends BoardWidget {
  kind: 'plant-summary';
  plant: PlantPublic;
  environment: EnvironmentPublic | null;
  node: NodePublic | null;
}

export interface EnvironmentHistoryWidget extends BoardWidget {
  kind: 'environment-history';
  environmentId: number;
}

export interface PlantHistoryWidget extends BoardWidget {
  kind: 'plant-history';
  plantId: number;
  cropId: number | null;
}

export type WidgetInstance =
  | EnvironmentWidget
  | EnvironmentLiveSensorsWidget
  | EnvironmentHistoryWidget
  | CanBusWidget
  | NodeMapWidget
  | ActiveCropsWidget
  | NodeWidget
  | FirmwareWidget
  | PlantSummaryWidget
  | PlantHistoryWidget;

export type WidgetKind = WidgetInstance['kind'];
