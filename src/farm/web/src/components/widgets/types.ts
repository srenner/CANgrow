import type { WidgetState } from '@/composables/useWidgetLayout';

export interface BoardWidget {
  id: string;
  kind: string;
  title: string;
  defaultState: WidgetState;
  /** Whether this widget's content responds to the board feed-rate slider. */
  usesFeedRate?: boolean;
}
