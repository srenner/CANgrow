import type { BoardWidget } from '@/components/widgets/types';
import type { WidgetState } from '@/composables/useWidgetLayout';

export type EnvironmentWidgetKind =
  | 'environment-summary'
  | 'stage-schedule'
  | 'live-temperature'
  | 'live-humidity';

export interface EnvironmentWidget extends BoardWidget {
  kind: EnvironmentWidgetKind;
  defaultState: WidgetState;
}

export const LIVE_TEMPERATURE_WIDGET_ID = 'live-temperature';
export const LIVE_HUMIDITY_WIDGET_ID = 'live-humidity';

export const ENVIRONMENT_WIDGETS: readonly EnvironmentWidget[] = [
  {
    id: 'environment-summary',
    kind: 'environment-summary',
    title: 'Environment Summary',
    defaultState: 'full',
  },
  {
    id: 'stage-schedule',
    kind: 'stage-schedule',
    title: 'Stage Schedule',
    defaultState: 'full',
  },
  {
    id: LIVE_TEMPERATURE_WIDGET_ID,
    kind: 'live-temperature',
    title: 'Live Temperature',
    defaultState: 'full',
  },
  {
    id: LIVE_HUMIDITY_WIDGET_ID,
    kind: 'live-humidity',
    title: 'Live Humidity',
    defaultState: 'full',
  },
];
