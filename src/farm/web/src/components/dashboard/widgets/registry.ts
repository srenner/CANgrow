import type { EnvironmentPublic } from '@/api/types.gen';
import type { WidgetState } from '@/composables/useDashboardLayout';

export type WidgetKind = 'environment' | 'node-map' | 'can-bus';

export interface WidgetKindDefinition {
  defaultState: WidgetState;
}

/** Each widget kind registers its own first-boot state here. */
export const WIDGET_KINDS: Record<WidgetKind, WidgetKindDefinition> = {
  environment: { defaultState: 'status' },
  'node-map': { defaultState: 'full' },
  'can-bus': { defaultState: 'dismissed' },
};

export interface EnvironmentWidget {
  id: string;
  kind: 'environment';
  title: string;
  defaultState: WidgetState;
  environment: EnvironmentPublic;
}

export interface NodeMapWidget {
  id: 'node-map';
  kind: 'node-map';
  title: string;
  defaultState: WidgetState;
}

export interface CanBusWidget {
  id: 'can-bus';
  kind: 'can-bus';
  title: string;
  defaultState: WidgetState;
}

export type DashboardWidget = EnvironmentWidget | NodeMapWidget | CanBusWidget;

export function environmentWidget(environment: EnvironmentPublic): EnvironmentWidget {
  return {
    id: `environment:${environment.id}`,
    kind: 'environment',
    title: environment.name,
    defaultState: WIDGET_KINDS.environment.defaultState,
    environment,
  };
}

export const NODE_MAP_WIDGET: NodeMapWidget = {
  id: 'node-map',
  kind: 'node-map',
  title: 'Node map',
  defaultState: WIDGET_KINDS['node-map'].defaultState,
};

export const CAN_BUS_WIDGET: CanBusWidget = {
  id: 'can-bus',
  kind: 'can-bus',
  title: 'CAN bus',
  defaultState: WIDGET_KINDS['can-bus'].defaultState,
};
