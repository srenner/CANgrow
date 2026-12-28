<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import ControlCenter from '@/components/control-center/ControlCenter.vue';
import CanBusTerminal from '@/components/control-center/CanBusTerminal.vue';
import NodeMapFullView from '@/components/dashboard/widgets/NodeMapFullView.vue';
import EnvironmentFullView from '@/components/dashboard/widgets/EnvironmentFullView.vue';
import CanBusStatus from '@/components/dashboard/widgets/CanBusStatus.vue';
import EnvironmentStatus from '@/components/dashboard/widgets/EnvironmentStatus.vue';
import NodeMapStatus from '@/components/dashboard/widgets/NodeMapStatus.vue';
import WidgetShell from '@/components/dashboard/widgets/WidgetShell.vue';
import {
  CAN_BUS_WIDGET,
  NODE_MAP_WIDGET,
  environmentWidget,
  type DashboardWidget,
} from '@/components/dashboard/widgets/registry';
import { useDashboardInventory } from '@/composables/useDashboardLive';
import {
  useDashboardLayout,
  type WidgetState,
} from '@/composables/useDashboardLayout';
import { buildEnvironmentContents } from '@/util/environmentContents';

defineOptions({ name: 'Dashboard' });

const {
  environments,
  plants,
  crops,
  loaded: dataLoaded,
  errors,
  dataRateBytesPerSecond,
} = useDashboardInventory();

function formatDataRate(bytesPerSecond: number): string {
  if (bytesPerSecond <= 0) return '0 B/s';
  if (bytesPerSecond < 1024) return `${Math.round(bytesPerSecond)} B/s`;
  if (bytesPerSecond < 1024 * 1024) return `${(bytesPerSecond / 1024).toFixed(1)} KB/s`;
  return `${(bytesPerSecond / (1024 * 1024)).toFixed(1)} MB/s`;
}

const formattedDataRate = computed(() => formatDataRate(dataRateBytesPerSecond.value));

const inventoryError = computed(
  () => errors.value.environments ?? errors.value.plants ?? errors.value.crops ?? null,
);

const activeEnvironments = computed(() => {
  const contents = buildEnvironmentContents(
    environments.value ?? [],
    crops.value ?? [],
    plants.value ?? [],
  );
  return (environments.value ?? []).filter(
    (env) => env.is_active && (contents.get(env.id)?.plants.length ?? 0) > 0,
  );
});

const {
  stateFor,
  setState,
  dismiss,
  restore,
  orderedIds,
  reorder,
  reconcile,
} = useDashboardLayout();

const widgets = computed<DashboardWidget[]>(() => [
  ...activeEnvironments.value.map(environmentWidget),
  NODE_MAP_WIDGET,
  CAN_BUS_WIDGET,
]);

const widgetIds = computed(() => widgets.value.map((widget) => widget.id));

const orderedWidgets = computed(() => {
  const byId = new Map(widgets.value.map((widget) => [widget.id, widget]));
  return orderedIds(widgetIds.value)
    .map((id) => byId.get(id))
    .filter((widget): widget is DashboardWidget => widget !== undefined);
});

watch(
  [dataLoaded, widgetIds],
  () => {
    if (dataLoaded.value) reconcile(widgetIds.value);
  },
  { immediate: true },
);

function widgetState(widget: DashboardWidget): WidgetState {
  return stateFor(widget.id, widget.defaultState);
}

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
  <div class="mx-auto w-full max-w-5xl space-y-4 px-4 py-6">
    <div class="flex items-center justify-end">
      <span
        class="inline-flex items-center rounded-full border border-gray-200 bg-white px-2.5 py-0.5 text-[11px] font-medium tabular-nums text-gray-500 shadow-sm dark:border-gray-800 dark:bg-gray-900 dark:text-gray-400"
        title="Dashboard data received over the last 5 seconds"
      >
        Dashboard data {{ formattedDataRate }}
      </span>
    </div>
    <p v-if="inventoryError" class="text-xs text-red-700 dark:text-red-300">
      {{ inventoryError }}
    </p>

    <ControlCenter>
      <WidgetShell
        v-for="widget in orderedWidgets"
        :key="widget.id"
        :widget-id="widget.id"
        :kind="widget.kind"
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
        <template #status>
          <EnvironmentStatus
            v-if="widget.kind === 'environment'"
            :environment="widget.environment"
          />
          <NodeMapStatus
            v-else-if="widget.kind === 'node-map'"
          />
          <CanBusStatus v-else />
        </template>

        <EnvironmentFullView
          v-if="widget.kind === 'environment'"
          :environment="widget.environment"
        />
        <NodeMapFullView v-else-if="widget.kind === 'node-map'" />
        <CanBusTerminal v-else />
      </WidgetShell>
    </ControlCenter>
  </div>
</template>

<style scoped></style>
