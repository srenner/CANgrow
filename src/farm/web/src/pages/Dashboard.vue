<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import type { EnvironmentPublic } from '@/api/types.gen';
import ControlCenter from '@/components/control-center/ControlCenter.vue';
import CanBusTerminal from '@/components/control-center/CanBusTerminal.vue';
import EnvironmentCard from '@/components/EnvironmentCard.vue';
import NodeDiagram from '@/components/dashboard/NodeDiagram.vue';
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
import { useDashboardData } from '@/composables/useDashboardData';
import {
  useDashboardLayout,
  type WidgetState,
} from '@/composables/useDashboardLayout';
import { useServiceStatus } from '@/composables/useServiceStatus';

defineOptions({ name: 'Dashboard' });

const { status: serviceStatus, error: serviceStatusError } = useServiceStatus();

const {
  environments,
  crops,
  plants,
  snapshots,
  nodes,
  environmentContents,
  environmentSchedules,
  activeEnvironments,
  environmentError,
  liveError,
  actionBusy,
  actionError,
  dataLoaded,
  placePlant,
  createEnvironment,
} = useDashboardData();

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

function nodeFor(env: EnvironmentPublic) {
  if (env.node_id == null) return null;
  return nodes.value.find((node) => node.id === env.node_id) ?? null;
}

function contentsFor(env: EnvironmentPublic) {
  return environmentContents.value.get(env.id);
}

function cropLabel(env: EnvironmentPublic): string | undefined {
  if (env.primary_crop_id == null) return undefined;
  const crop = crops.value.find((item) => item.id === env.primary_crop_id);
  return crop?.name ?? `Crop ${env.primary_crop_id}`;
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
    <p v-if="environmentError" class="text-xs text-red-700 dark:text-red-300">
      {{ environmentError }}
    </p>
    <p v-if="liveError" class="text-xs text-amber-700 dark:text-amber-400">
      {{ liveError }}
    </p>

    <ControlCenter>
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
        @restore="restore(widget.id, widget.defaultState)"
        @drag-start="startDrag(widget.id)"
        @drag-end="endDrag"
        @dragover="onDragOver($event, widget.id)"
        @dragleave="onDragLeave($event, widget.id)"
        @drop="onDrop($event, widget.id)"
      >
        <template #status>
          <EnvironmentStatus
            v-if="widget.kind === 'environment'"
            :snapshot="snapshots.get(widget.environment.id)"
            :node="nodeFor(widget.environment)"
            :plant-count="contentsFor(widget.environment)?.plants.length ?? 0"
          />
          <NodeMapStatus
            v-else-if="widget.kind === 'node-map'"
            :nodes="nodes"
            :service-status="serviceStatus"
            :service-status-error="serviceStatusError"
          />
          <CanBusStatus
            v-else
            :service-status="serviceStatus"
            :service-status-error="serviceStatusError"
          />
        </template>

        <EnvironmentCard
          v-if="widget.kind === 'environment'"
          embedded
          :env="widget.environment"
          :snapshot="snapshots.get(widget.environment.id)"
          :crop-label="cropLabel(widget.environment)"
          :node="nodeFor(widget.environment)"
          :crops="contentsFor(widget.environment)?.crops ?? []"
          :plants="contentsFor(widget.environment)?.plants ?? []"
          :schedule="environmentSchedules.get(widget.environment.id) ?? null"
        />
        <NodeDiagram
          v-else-if="widget.kind === 'node-map'"
          :nodes="nodes"
          :environments="environments"
          :plants="plants"
          :environment-contents="environmentContents"
          :service-status="serviceStatus"
          :service-status-error="serviceStatusError"
          :busy="actionBusy"
          :action-error="actionError"
          @place-plant="placePlant"
          @create-environment="createEnvironment"
        />
        <CanBusTerminal
          v-else
          :service-status="serviceStatus"
          :service-status-error="serviceStatusError"
        />
      </WidgetShell>
    </ControlCenter>
  </div>
</template>

<style scoped></style>
