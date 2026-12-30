import type { BoardWidget } from '@/components/widgets/types';

export type PlantWidgetKind =
  | 'plant-summary'
  | 'live-sensors'
  | 'plant-history'
  | 'node';

export interface PlantWidget extends BoardWidget {
  kind: PlantWidgetKind;
}

export const LIVE_SENSORS_WIDGET_ID = 'live-sensors';

export const PLANT_WIDGETS: readonly PlantWidget[] = [
  {
    id: 'plant-summary',
    kind: 'plant-summary',
    title: 'Plant Summary',
    defaultState: 'full',
  },
  {
    id: LIVE_SENSORS_WIDGET_ID,
    kind: 'live-sensors',
    title: 'Live Sensors',
    defaultState: 'full',
  },
  {
    id: 'plant-history',
    kind: 'plant-history',
    title: 'Plant History',
    defaultState: 'full',
  },
  {
    id: 'node',
    kind: 'node',
    title: 'Node',
    defaultState: 'full',
  },
];
