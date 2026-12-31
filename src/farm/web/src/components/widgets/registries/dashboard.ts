import type { EnvironmentPublic } from '@/api/types.gen';
import type {
  ActiveCropsWidget,
  CanBusWidget,
  EnvironmentWidget,
} from '@/components/widgets/types';

export function environmentWidget(environment: EnvironmentPublic): EnvironmentWidget {
  return {
    id: `environment:${environment.id}`,
    kind: 'environment',
    title: environment.name,
    defaultState: 'status',
    primaryLink: {
      to: `/environment/${environment.id}`,
      ariaLabel: `View details for ${environment.name}`,
    },
    environment,
  };
}

export const ACTIVE_CROPS_WIDGET: ActiveCropsWidget = {
  id: 'active-crops',
  kind: 'active-crops',
  title: 'Active crops',
  defaultState: 'full',
  primaryLink: {
    to: '/crops',
    ariaLabel: 'View crops',
  },
};

export const CAN_BUS_WIDGET: CanBusWidget = {
  id: 'can-bus',
  kind: 'can-bus',
  title: 'CAN bus',
  defaultState: 'full',
  primaryLink: {
    to: '/nodes',
    ariaLabel: 'View CAN nodes',
  },
};

export type DashboardWidget =
  | EnvironmentWidget
  | ActiveCropsWidget
  | CanBusWidget;
