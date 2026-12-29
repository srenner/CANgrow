import type { RouteLocationRaw } from 'vue-router';
import type { WidgetState } from '@/composables/useWidgetLayout';

export interface WidgetPrimaryLink {
  to: RouteLocationRaw;
  /** Optional visible text shown beside the icon; icon-only when omitted. */
  label?: string;
  /** Accessible name/tooltip; defaults to `label` or the widget title. */
  ariaLabel?: string;
}

export interface BoardWidget {
  id: string;
  kind: string;
  title: string;
  defaultState: WidgetState;
  /** Navigation target rendered as a link in the widget shell. */
  primaryLink?: WidgetPrimaryLink;
}
