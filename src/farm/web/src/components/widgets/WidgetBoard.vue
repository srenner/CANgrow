<script setup lang="ts" generic="T extends BoardWidget">
import { computed, ref, watch } from 'vue';
import RateSlider from '@/components/ui/RateSlider.vue';
import WidgetShell from '@/components/widgets/WidgetShell.vue';
import type { BoardWidget } from '@/components/widgets/types';
import { useFeedRate } from '@/composables/useFeedRate';
import { useWidgetLayout, type WidgetState } from '@/composables/useWidgetLayout';

defineOptions({ name: 'WidgetBoard' });

const props = withDefaults(defineProps<{
  widgets: readonly T[];
  scopeKey: string;
  reconcileReady?: boolean;
}>(), {
  reconcileReady: true,
});

const {
  stateFor,
  setState,
  dismiss,
  restore,
  orderedIds,
  reorder,
  reconcile,
} = useWidgetLayout(() => props.scopeKey);

const widgetIds = computed(() => props.widgets.map((widget) => widget.id));
const widgetIdsKey = computed(() => widgetIds.value.join('|'));

watch(
  [() => props.reconcileReady, widgetIdsKey],
  () => {
    if (props.reconcileReady) reconcile(widgetIds.value);
  },
  { immediate: true },
);

const orderedWidgets = computed<T[]>(() => {
  const byId = new Map(props.widgets.map((widget) => [widget.id, widget]));
  return orderedIds(widgetIds.value)
    .map((id) => byId.get(id))
    .filter((widget): widget is T => widget !== undefined);
});

function widgetState(widget: T): WidgetState {
  return stateFor(widget.id, widget.defaultState);
}

const {
  feedRate,
  label: feedRateLabel,
  min: feedRateMin,
  max: feedRateMax,
  step: feedRateStep,
} = useFeedRate();

const showFeedRate = computed(() =>
  orderedWidgets.value.some(
    (widget) => widget.usesFeedRate && widgetState(widget) === 'full',
  ),
);

const draggingId = ref<string | null>(null);
const dropTarget = ref<{ id: string; position: 'before' | 'after' } | null>(null);

function startDrag(id: string): void {
  draggingId.value = id;
  dropTarget.value = null;
}

function endDrag(): void {
  draggingId.value = null;
  dropTarget.value = null;
}

function dropPositionFor(id: string): 'before' | 'after' | null {
  return dropTarget.value?.id === id ? dropTarget.value.position : null;
}

function dropPositionFromEvent(event: DragEvent): 'before' | 'after' {
  const el = event.currentTarget as HTMLElement | null;
  if (!el) return 'before';
  const rect = el.getBoundingClientRect();
  return event.clientY < rect.top + rect.height / 2 ? 'before' : 'after';
}

function onDragOver(event: DragEvent, targetId: string): void {
  if (!draggingId.value || draggingId.value === targetId) return;
  event.preventDefault();
  if (event.dataTransfer) event.dataTransfer.dropEffect = 'move';
  const position = dropPositionFromEvent(event);
  if (dropTarget.value?.id !== targetId || dropTarget.value.position !== position) {
    dropTarget.value = { id: targetId, position };
  }
}

function onDragLeave(event: DragEvent, targetId: string): void {
  const current = event.currentTarget as Element | null;
  const related = event.relatedTarget as Node | null;
  if (current && related && current.contains(related)) return;
  if (dropTarget.value?.id === targetId) dropTarget.value = null;
}

function onDrop(event: DragEvent, targetId: string): void {
  const dragged = draggingId.value;
  if (!dragged || dragged === targetId) {
    endDrag();
    return;
  }
  event.preventDefault();
  const position =
    dropTarget.value?.id === targetId
      ? dropTarget.value.position
      : dropPositionFromEvent(event);
  const ids = orderedWidgets.value.map((widget) => widget.id).filter((id) => id !== dragged);
  const targetIndex = ids.indexOf(targetId);
  if (targetIndex !== -1) {
    ids.splice(position === 'before' ? targetIndex : targetIndex + 1, 0, dragged);
    reorder(ids);
  }
  endDrag();
}
</script>

<template>
  <section aria-label="Widgets" class="space-y-6">
    <WidgetShell
      v-for="widget in orderedWidgets"
      :key="widget.id"
      :widget-id="widget.id"
      :title="widget.title"
      :state="widgetState(widget)"
      :dragging="draggingId === widget.id"
      :drop-position="dropPositionFor(widget.id)"
      @expand="setState(widget.id, 'full')"
      @minimize="setState(widget.id, 'status')"
      @dismiss="dismiss(widget.id, widget.defaultState)"
      @restore="restore(widget.id)"
      @drag-start="startDrag(widget.id)"
      @drag-end="endDrag"
      @dragover="onDragOver($event, widget.id)"
      @dragleave="onDragLeave($event, widget.id)"
      @drop="onDrop($event, widget.id)"
    >
      <template #icon>
        <slot name="icon" :widget="widget" />
      </template>
      <template #status>
        <slot name="status" :widget="widget" />
      </template>
      <slot :widget="widget" />
    </WidgetShell>
  </section>
  <RateSlider
    v-if="showFeedRate"
    v-model="feedRate"
    :min="feedRateMin"
    :max="feedRateMax"
    :step="feedRateStep"
    :label="feedRateLabel"
  />
</template>
