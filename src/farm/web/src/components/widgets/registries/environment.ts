import type { EnvironmentPublic, NodePublic } from '@/api/types.gen';
import type { WidgetInstance } from '@/components/widgets/types';

export const LIVE_SENSORS_WIDGET_ID = 'live-sensors';

export function environmentPageWidgets(
  environment: EnvironmentPublic,
  node: NodePublic | null,
): WidgetInstance[] {
  return [
    {
      id: 'environment',
      kind: 'environment',
      title: 'Environment Summary',
      defaultState: 'full',
      environment,
    },
    {
      id: 'environment-history',
      kind: 'environment-history',
      title: 'Environment History',
      defaultState: 'full',
      environmentId: environment.id,
    },
    {
      id: 'node',
      kind: 'node',
      title: 'Node',
      defaultState: 'full',
      node,
      missingNodeMessage: 'No node linked to this environment.',
      linkedPlant: null,
      linkedEnvironment: environment,
      plantLocation: 'Unplaced',
      environments: [environment],
      plantSortOrder: 0,
      environmentSortOrder: 1,
    },
  ];
}
