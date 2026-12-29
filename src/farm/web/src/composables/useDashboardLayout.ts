import { useWidgetLayout } from '@/composables/useWidgetLayout';

export type {
  WidgetState,
  WidgetNonDismissedState as WidgetNonDismissedState,
  WidgetLayoutData as DashboardLayoutData,
} from '@/composables/useWidgetLayout';

export const DASHBOARD_LAYOUT_STORAGE_KEY = 'cangrow.dashboard.v1';

export function useDashboardLayout() {
  return useWidgetLayout(DASHBOARD_LAYOUT_STORAGE_KEY);
}
