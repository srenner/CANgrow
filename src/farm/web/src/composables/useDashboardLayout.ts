import { ref } from 'vue';

export type WidgetState = 'dismissed' | 'status' | 'full';
export type WidgetNonDismissedState = Exclude<WidgetState, 'dismissed'>;

export interface DashboardLayoutData {
  order: string[];
  states: Record<string, WidgetState>;
  restoreStates: Record<string, WidgetNonDismissedState>;
}

export const DASHBOARD_LAYOUT_STORAGE_KEY = 'cangrow.dashboard.v1';

function isWidgetState(value: unknown): value is WidgetState {
  return value === 'dismissed' || value === 'status' || value === 'full';
}

function isNonDismissedState(value: unknown): value is WidgetNonDismissedState {
  return value === 'status' || value === 'full';
}

function emptyLayout(): DashboardLayoutData {
  return { order: [], states: {}, restoreStates: {} };
}

function loadLayout(): DashboardLayoutData {
  try {
    const raw = localStorage.getItem(DASHBOARD_LAYOUT_STORAGE_KEY);
    if (!raw) return emptyLayout();
    const parsed: unknown = JSON.parse(raw);
    if (typeof parsed !== 'object' || parsed === null) return emptyLayout();
    const record = parsed as Record<string, unknown>;
    const order = Array.isArray(record.order)
      ? record.order.filter((id): id is string => typeof id === 'string')
      : [];
    const states: Record<string, WidgetState> = {};
    if (typeof record.states === 'object' && record.states !== null) {
      for (const [id, value] of Object.entries(record.states as Record<string, unknown>)) {
        if (isWidgetState(value)) states[id] = value;
      }
    }
    const restoreStates: Record<string, WidgetNonDismissedState> = {};
    if (typeof record.restoreStates === 'object' && record.restoreStates !== null) {
      for (const [id, value] of Object.entries(
        record.restoreStates as Record<string, unknown>,
      )) {
        if (isNonDismissedState(value)) restoreStates[id] = value;
      }
    }
    for (const [id, value] of Object.entries(states)) {
      if (isNonDismissedState(value) && restoreStates[id] === undefined) {
        restoreStates[id] = value;
      }
    }
    return { order, states, restoreStates };
  } catch {
    return emptyLayout();
  }
}

export function useDashboardLayout() {
  const layout = ref<DashboardLayoutData>(loadLayout());

  function persist(): void {
    try {
      localStorage.setItem(DASHBOARD_LAYOUT_STORAGE_KEY, JSON.stringify(layout.value));
    } catch {
      // Storage can be unavailable (private mode/quota); layout still works for the session.
    }
  }

  function stateFor(id: string, defaultState: WidgetState): WidgetState {
    return layout.value.states[id] ?? defaultState;
  }

  function setState(id: string, state: WidgetState): void {
    layout.value.states[id] = state;
    if (state !== 'dismissed') layout.value.restoreStates[id] = state;
    persist();
  }

  function dismiss(id: string, defaultState: WidgetState): void {
    const current = stateFor(id, defaultState);
    if (current !== 'dismissed') layout.value.restoreStates[id] = current;
    setState(id, 'dismissed');
  }

  function restore(id: string, defaultState: WidgetState): void {
    const previous =
      layout.value.restoreStates[id] ??
      (defaultState === 'dismissed' ? 'status' : defaultState);
    setState(id, previous);
  }

  function orderedIds(defaultOrder: string[]): string[] {
    const available = new Set(defaultOrder);
    const seen = new Set<string>();
    const result: string[] = [];
    for (const id of layout.value.order) {
      if (available.has(id) && !seen.has(id)) {
        seen.add(id);
        result.push(id);
      }
    }
    for (const id of defaultOrder) {
      if (!seen.has(id)) result.push(id);
    }
    return result;
  }

  function reorder(ids: string[]): void {
    layout.value.order = [...ids];
    persist();
  }

  function reconcile(availableIds: string[]): void {
    const available = new Set(availableIds);
    const nextOrder = orderedIds(availableIds);
    let changed = false;
    if (
      nextOrder.length !== layout.value.order.length ||
      nextOrder.some((id, index) => id !== layout.value.order[index])
    ) {
      layout.value.order = nextOrder;
      changed = true;
    }
    for (const id of Object.keys(layout.value.states)) {
      if (!available.has(id)) {
        delete layout.value.states[id];
        changed = true;
      }
    }
    for (const id of Object.keys(layout.value.restoreStates)) {
      if (!available.has(id)) {
        delete layout.value.restoreStates[id];
        changed = true;
      }
    }
    if (changed) persist();
  }

  return { layout, stateFor, setState, dismiss, restore, orderedIds, reorder, reconcile };
}
