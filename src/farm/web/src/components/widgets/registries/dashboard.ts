import type { EnvironmentPublic } from '@/api/types.gen';
import type { BoardWidget } from '@/components/widgets/types';
import type { WidgetState } from '@/composables/useWidgetLayout';

export type WidgetKind = 'environment' | 'can-bus';

export interface WidgetKindDefinition {
  defaultState: WidgetState;
}

/** Each widget kind registers its own first-boot state here. */
export const WIDGET_KINDS: Record<WidgetKind, WidgetKindDefinition> = {
  environment: { defaultState: 'status' },
  'can-bus': { defaultState: 'full' },
};

export interface EnvironmentWidget extends BoardWidget {
  kind: 'environment';
  environment: EnvironmentPublic;
}

export interface CanBusWidget extends BoardWidget {
  id: 'can-bus';
  kind: 'can-bus';
}

export type DashboardWidget = EnvironmentWidget | CanBusWidget;

export function environmentWidget(environment: EnvironmentPublic): EnvironmentWidget {
  return {
    id: `environment:${environment.id}`,
    kind: 'environment',
    title: environment.name,
    defaultState: WIDGET_KINDS.environment.defaultState,
    primaryLink: {
      to: `/environment/${environment.id}`,
      ariaLabel: `View details for ${environment.name}`,
    },
    environment,
  };
}

export const CAN_BUS_WIDGET: CanBusWidget = {
  id: 'can-bus',
  kind: 'can-bus',
  title: 'CAN bus',
  defaultState: WIDGET_KINDS['can-bus'].defaultState,
  primaryLink: {
    to: '/nodes',
    ariaLabel: 'View CAN nodes',
  },
};
