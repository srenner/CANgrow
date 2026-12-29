import type { WidgetState } from '@/composables/useWidgetLayout';

export interface BoardWidget {
  id: string;
  kind: string;
  title: string;
  defaultState: WidgetState;
}
