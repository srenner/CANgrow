import type { EnvironmentPublic, NodePublic, PlantPublic } from '@/api/types.gen';
import type { WidgetInstance } from '@/components/widgets/types';

export const LIVE_SENSORS_WIDGET_ID = 'live-sensors';

export interface PlantPageWidgetOptions {
  plant: PlantPublic;
  node: NodePublic | null;
  environment: EnvironmentPublic | null;
  environmentId: number | null;
  soilMoistureRange: [number, number] | null;
  plantLocation: string;
}

export function plantPageWidgets({
  plant,
  node,
  environment,
  environmentId,
  soilMoistureRange,
  plantLocation,
}: PlantPageWidgetOptions): WidgetInstance[] {
  return [
    {
      id: 'plant-summary',
      kind: 'plant-summary',
      title: 'Plant Summary',
      defaultState: 'full',
      plant,
      environment,
      node,
    },
    {
      id: LIVE_SENSORS_WIDGET_ID,
      kind: 'plant-live-sensors',
      title: 'Live Sensors',
      defaultState: 'full',
      plantId: plant.id,
      environmentId,
      soilMoistureRange,
    },
    {
      id: 'plant-history',
      kind: 'plant-history',
      title: 'Plant History',
      defaultState: 'full',
      plantId: plant.id,
      cropId: plant.crop_id ?? null,
    },
    {
      id: 'node',
      kind: 'node',
      title: 'Node',
      defaultState: 'full',
      node,
      missingNodeMessage: 'No node linked to this plant.',
      linkedPlant: plant,
      linkedEnvironment: environment,
      plantLocation,
      environments: environment ? [environment] : [],
      plantSortOrder: 0,
      environmentSortOrder: 1,
    },
  ];
}
