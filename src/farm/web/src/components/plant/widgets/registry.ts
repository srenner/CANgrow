import type { BoardWidget } from '@/components/widgets/types';
import type { WidgetState } from '@/composables/useWidgetLayout';

export type PlantWidgetKind =
  | 'plant-summary'
  | 'live-temperature'
  | 'live-moisture'
  | 'readings-by-stage'
  | 'plant-history';

export interface PlantWidget extends BoardWidget {
  kind: PlantWidgetKind;
  defaultState: WidgetState;
}

export const LIVE_TEMPERATURE_WIDGET_ID = 'live-temperature';
export const LIVE_MOISTURE_WIDGET_ID = 'live-moisture';

export const PLANT_WIDGETS: readonly PlantWidget[] = [
  {
    id: 'plant-summary',
    kind: 'plant-summary',
    title: 'Plant Summary',
    defaultState: 'full',
  },
  {
    id: LIVE_TEMPERATURE_WIDGET_ID,
    kind: 'live-temperature',
    title: 'Live Temperature',
    defaultState: 'full',
  },
  {
    id: LIVE_MOISTURE_WIDGET_ID,
    kind: 'live-moisture',
    title: 'Live Moisture',
    defaultState: 'full',
  },
  {
    id: 'readings-by-stage',
    kind: 'readings-by-stage',
    title: 'Readings by Stage',
    defaultState: 'full',
  },
  {
    id: 'plant-history',
    kind: 'plant-history',
    title: 'Plant History',
    defaultState: 'full',
  },
];
