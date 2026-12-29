import type { BoardWidget } from '@/components/widgets/types';

export type EnvironmentWidgetKind =
  | 'environment-summary'
  | 'stage-schedule'
  | 'live-sensors'
  | 'node';

export interface EnvironmentWidget extends BoardWidget {
  kind: EnvironmentWidgetKind;
}

export const LIVE_SENSORS_WIDGET_ID = 'live-sensors';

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
    id: LIVE_SENSORS_WIDGET_ID,
    kind: 'live-sensors',
    title: 'Live Sensors',
    defaultState: 'full',
  },
  {
    id: 'node',
    kind: 'node',
    title: 'Node',
    defaultState: 'full',
  },
];
