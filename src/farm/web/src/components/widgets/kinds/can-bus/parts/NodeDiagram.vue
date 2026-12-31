<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import type {
  EnvironmentPublic,
  NodePublic,
  PlantPublic,
  SystemStatusPublic,
} from '@/api/types.gen';
import CanChipGlyph from '@/components/CanChipGlyph.vue';
import NewNodeCard from '@/components/nodes/NewNodeCard.vue';
import type { EnvironmentContents } from '@/util/environmentContents';
import { formatDateTime } from '@/util/dates';
import {
  nodeConnectivity,
  nodeTypeLabel,
  type NodeConnectivityValue,
} from '@/util/nodes';
import { getServiceStatusBadge, type ServiceStatusTone } from '@/util/serviceStatus';

const router = useRouter();

const props = defineProps<{
  nodes: NodePublic[];
  environments: EnvironmentPublic[];
  plants: PlantPublic[];
  environmentContents: Map<number, EnvironmentContents>;
  serviceStatus?: SystemStatusPublic | null;
  serviceStatusError?: string | null;
  busy?: boolean;
  actionError?: string | null;
}>();

const emit = defineEmits<{
  'place-plant': [node: NodePublic, environmentId: number];
  'create-environment': [node: NodePublic];
  'dragging-change': [boolean];
}>();

interface DiagramItem {
  node: NodePublic;
  plant?: PlantPublic;
}

interface DiagramGroup {
  key: string;
  environmentId: number;
  title: string;
  items: DiagramItem[];
}

interface LaidOutGroup extends DiagramGroup {
  x: number;
  y: number;
  width: number;
  height: number;
  centerY: number;
  cards: { item: DiagramItem; x: number; y: number }[];
}

const CARD_W = 220;
const CARD_H = 100;
const CARD_GAP = 10;
const GROUP_PAD = 14;
const GROUP_HEADER = 34;
const GROUP_GAP = 20;
const MARGIN = 12;
/** Gap between the "Node map" header and the diagram, in CSS pixels. */
const DIAGRAM_GAP_PX = 16;
/** Empty environment-sized rows kept below the bus for new environments. */
const EXTRA_ENVIRONMENT_SLOTS = 1;
const FARM_W = 160;
const FARM_H = 76;
const FARM_GAP = 36;

const STATUS_ICON_CLASS: Record<NodeConnectivityValue, string> = {
  online: 'text-emerald-600 dark:text-emerald-400',
  offline: 'text-red-600 dark:text-red-400',
  unknown: 'text-gray-400 dark:text-gray-500',
};

const STATUS_LABEL: Record<NodeConnectivityValue, string> = {
  online: 'Online',
  offline: 'Offline',
  unknown: 'Unknown',
};
const CAN_ICON_SCALE = 14 / 24;

const activeNodes = computed(() => props.nodes.filter((node) => node.is_active));
const starterNode = (node: NodePublic): boolean =>
  node.is_starter || node.node_type === 'unknown';
const newNodes = computed(() =>
  activeNodes.value
    .filter((node) => node.status === 'discovered')
    .sort((a, b) => {
      const rank = (node: NodePublic) => {
        if (starterNode(node)) return 2;
        return node.node_type === 'environment' ? 0 : 1;
      };
      return rank(a) - rank(b);
    }),
);
const newEnvironmentNodes = computed(() =>
  newNodes.value.filter(
    (node) => !starterNode(node) && node.node_type === 'environment',
  ),
);
const newPlantNodes = computed(() =>
  newNodes.value.filter((node) => !starterNode(node) && node.node_type === 'plant'),
);
const newStarterNodes = computed(() => newNodes.value.filter(starterNode));

const dragging = ref<{ id: number; nodeType: string } | null>(null);
const dropTarget = ref<string | null>(null);
const nowMs = ref(Date.now());
let nowTimer: ReturnType<typeof setInterval> | null = null;

onMounted(() => {
  nowTimer = setInterval(() => {
    nowMs.value = Date.now();
  }, 1000);
});

onBeforeUnmount(() => {
  if (nowTimer !== null) {
    clearInterval(nowTimer);
    nowTimer = null;
  }
});

const SERVICE_STATUS_CLASS: Record<ServiceStatusTone, string> = {
  online: 'fill-emerald-700 dark:fill-emerald-400',
  offline: 'fill-red-600 dark:fill-red-400',
  checking: 'fill-gray-500 dark:fill-gray-400',
};

const serviceBadge = computed(() =>
  getServiceStatusBadge(props.serviceStatus, props.serviceStatusError),
);

const serviceStatusClass = computed(() => SERVICE_STATUS_CLASS[serviceBadge.value.tone]);
const serviceBadgeLabel = computed(() => {
  const badge = serviceBadge.value;
  return badge.transport
    ? `${badge.label} · ${badge.transport.toUpperCase()}`
    : badge.label;
});

const serviceStatusTooltip = computed(() => {
  if (props.serviceStatusError) {
    return `Farm service unavailable: ${props.serviceStatusError}`;
  }
  const lastSeenAt = props.serviceStatus?.last_seen_at;
  if (lastSeenAt != null) {
    return `${serviceBadgeLabel.value} · last heartbeat ${formatDateTime(lastSeenAt)}`;
  }
  return 'Waiting for the CAN service heartbeat';
});

function draggedNode(): NodePublic | null {
  if (!dragging.value) return null;
  return activeNodes.value.find((node) => node.id === dragging.value?.id) ?? null;
}

function onCardDragStart(event: DragEvent, node: NodePublic): void {
  if (props.busy || starterNode(node)) {
    event.preventDefault();
    return;
  }
  dragging.value = { id: node.id, nodeType: node.node_type };
  emit('dragging-change', true);
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move';
    event.dataTransfer.setData('text/plain', node.hardware_uid);
  }
}

function onCardDragEnd(): void {
  const wasDragging = dragging.value !== null;
  dragging.value = null;
  dropTarget.value = null;
  if (wasDragging) emit('dragging-change', false);
}

function isInsideCurrentTarget(event: DragEvent): boolean {
  const current = event.currentTarget as Element | null;
  const related = event.relatedTarget as Node | null;
  return Boolean(current && related && current.contains(related));
}

function onGroupDragOver(event: DragEvent, groupKey: string): void {
  if (dragging.value?.nodeType !== 'plant') return;
  event.preventDefault();
  if (event.dataTransfer) event.dataTransfer.dropEffect = 'move';
  dropTarget.value = groupKey;
}

function onGroupDragLeave(event: DragEvent, groupKey: string): void {
  if (isInsideCurrentTarget(event)) return;
  if (dropTarget.value === groupKey) dropTarget.value = null;
}

function onGroupDrop(event: DragEvent, group: LaidOutGroup): void {
  if (dragging.value?.nodeType !== 'plant') return;
  event.preventDefault();
  const node = draggedNode();
  onCardDragEnd();
  if (node) emit('place-plant', node, group.environmentId);
}

function onBusDragOver(event: DragEvent): void {
  if (dragging.value?.nodeType !== 'environment') return;
  event.preventDefault();
  if (event.dataTransfer) event.dataTransfer.dropEffect = 'move';
  dropTarget.value = 'bus';
}

function onBusDragLeave(event: DragEvent): void {
  if (isInsideCurrentTarget(event)) return;
  if (dropTarget.value === 'bus') dropTarget.value = null;
}

function onBusDrop(event: DragEvent): void {
  if (dragging.value?.nodeType !== 'environment') return;
  event.preventDefault();
  const node = draggedNode();
  onCardDragEnd();
  if (node) emit('create-environment', node);
}

function statusIconClass(node: NodePublic): string {
  return STATUS_ICON_CLASS[nodeConnectivity(node.last_seen_at, nowMs.value)];
}

function statusLabel(node: NodePublic): string {
  return STATUS_LABEL[nodeConnectivity(node.last_seen_at, nowMs.value)];
}

function isEnvironmentCard(item: DiagramItem): boolean {
  return item.node.node_type === 'environment';
}

function isClickableCard(item: DiagramItem): boolean {
  return isEnvironmentCard(item) || item.plant != null;
}

function cardAriaLabel(item: DiagramItem, groupTitle: string): string | undefined {
  if (isEnvironmentCard(item)) return `Open environment ${groupTitle}`;
  if (item.plant) return `Open plant ${item.plant.name}`;
  return undefined;
}

function onCardClick(item: DiagramItem, environmentId: number): void {
  if (isEnvironmentCard(item)) openEnvironment(environmentId);
  else if (item.plant) openPlant(item.plant.id);
}

function openEnvironment(environmentId: number): void {
  void router.push(`/environment/${environmentId}`);
}

function openPlant(plantId: number): void {
  void router.push(`/plant/${plantId}`);
}

function truncate(text: string, max: number): string {
  return text.length > max ? `${text.slice(0, max - 1)}…` : text;
}

function nodeTitle(node: NodePublic): string {
  return node.name || node.hardware_uid;
}

function plantLabel(plant: PlantPublic): string {
  return `${plant.name} · ${plant.species}`;
}

function cardTooltip(item: DiagramItem): string {
  const parts = [
    nodeTitle(item.node),
    item.node.hardware_uid,
    nodeTypeLabel(item.node.node_type),
    `Status: ${statusLabel(item.node)}`,
  ];
  if (item.node.node_id != null) parts.push(`Node Id: ${item.node.node_id}`);
  if (item.node.last_seen_at != null) parts.push(`Last seen: ${formatDateTime(item.node.last_seen_at)}`);
  if (item.plant) parts.push(`Plant: ${item.plant.name} (${item.plant.species})`);
  return parts.join(' · ');
}

const groups = computed<DiagramGroup[]>(() => {
  const nodeById = new Map(activeNodes.value.map((node) => [node.id, node]));
  const plantByNodeId = new Map<number, PlantPublic>();
  for (const plant of props.plants) {
    if (plant.node_id != null) plantByNodeId.set(plant.node_id, plant);
  }

  const placed = new Set<number>();
  const result: DiagramGroup[] = [];

  for (const environment of props.environments) {
    if (!environment.is_active) continue;
    const items: DiagramItem[] = [];
    if (environment.node_id != null) {
      const node = nodeById.get(environment.node_id);
      if (node) {
        items.push({ node, plant: plantByNodeId.get(node.id) });
        placed.add(node.id);
      }
    }
    for (const plant of props.environmentContents.get(environment.id)?.plants ?? []) {
      if (plant.node_id == null) continue;
      const node = nodeById.get(plant.node_id);
      if (!node || placed.has(node.id)) continue;
      items.push({ node, plant });
      placed.add(node.id);
    }
    if (items.length) {
      result.push({
        key: `environment-${environment.id}`,
        environmentId: environment.id,
        title: environment.name,
        items,
      });
    }
  }

  return result;
});

const layout = computed(() => {
  const rowHeight = GROUP_HEADER + CARD_H + GROUP_PAD;
  const farmX = MARGIN;
  const farmY = MARGIN;
  const busX = farmX + FARM_W / 2;
  const busStartY = farmY + FARM_H;
  const groupsX = busX + FARM_GAP;
  const groupsStartY = farmY + FARM_H + GROUP_GAP;

  let cursorY = groupsStartY;
  const laidOutGroups: LaidOutGroup[] = groups.value.map((group) => {
    const y = cursorY;
    cursorY += rowHeight + GROUP_GAP;
    const width =
      GROUP_PAD * 2 +
      group.items.length * CARD_W +
      (group.items.length - 1) * CARD_GAP;
    return {
      ...group,
      x: groupsX,
      y,
      width,
      height: rowHeight,
      centerY: y + rowHeight / 2,
      cards: group.items.map((item, index) => ({
        item,
        x: groupsX + GROUP_PAD + index * (CARD_W + CARD_GAP),
        y: y + GROUP_HEADER,
      })),
    };
  });

  const maxGroupRight = laidOutGroups.reduce(
    (max, group) => Math.max(max, group.x + group.width),
    groupsX,
  );
  const width = Math.max(720, maxGroupRight + MARGIN);
  const reservedHeight = EXTRA_ENVIRONMENT_SLOTS * (rowHeight + GROUP_GAP);
  const lastGroupBottom = laidOutGroups.reduce(
    (bottom, group) => Math.max(bottom, group.y + rowHeight),
    groupsStartY - GROUP_GAP,
  );
  const contentBottom = Math.max(
    lastGroupBottom + reservedHeight,
    farmY + FARM_H,
  );
  const height = contentBottom + MARGIN;

  return {
    width,
    height,
    viewBox: `0 0 ${width} ${height}`,
    groups: laidOutGroups,
    farmX,
    farmY,
    farmCenterX: farmX + FARM_W / 2,
    busX,
    busStartY,
    busEndY: contentBottom,
  };
});
</script>

<template>
  <div>
    <p
      v-if="actionError"
      class="mt-3 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300"
    >
      {{ actionError }}
    </p>

    <p v-if="!activeNodes.length" class="mt-3 text-sm text-gray-500 dark:text-gray-400">
      No active nodes on the bus yet.
    </p>

    <div v-else class="overflow-x-auto" :style="{ marginTop: `${DIAGRAM_GAP_PX}px` }">
      <svg
        :viewBox="layout.viewBox"
        :style="{ minWidth: `${layout.width}px` }"
        class="h-auto w-full"
        role="img"
        aria-labelledby="node-diagram-title node-diagram-desc"
      >
        <title id="node-diagram-title">CAN node map</title>
        <desc id="node-diagram-desc">
          The farm connects to a CAN bus with all active environment controllers and plant monitors,
          grouped by environment and showing their connectivity status. Farm service status:
          {{ serviceBadgeLabel }}.
        </desc>

        <!-- CAN bus: farm terminates the top end -->
        <path
          :d="`M ${layout.busX} ${layout.busStartY} V ${layout.busEndY}`"
          class="fill-none"
          :class="
            dropTarget === 'bus'
              ? 'stroke-amber-500 dark:stroke-amber-400'
              : 'stroke-gray-400 dark:stroke-gray-500'
          "
          stroke-width="3"
          stroke-linecap="round"
        />
        <text
          :x="layout.busX + 12"
          :y="layout.busEndY - 6"
          class="fill-gray-500 dark:fill-gray-400"
          font-size="11"
        >
          {{ dropTarget === 'bus' ? 'Drop to create environment' : 'CAN bus' }}
        </text>
        <rect
          :x="layout.busX - 18"
          :y="layout.busStartY"
          :width="36"
          :height="Math.max(1, layout.busEndY - layout.busStartY)"
          fill="transparent"
          pointer-events="all"
          @dragover="onBusDragOver"
          @dragleave="onBusDragLeave"
          @drop="onBusDrop"
        />

        <!-- Farm controller node -->
        <rect
          :x="layout.farmX"
          :y="layout.farmY"
          :width="FARM_W"
          :height="FARM_H"
          rx="14"
          stroke-width="1.5"
          class="fill-white stroke-gray-200 dark:fill-gray-900 dark:stroke-gray-700"
        />
        <text
          :x="layout.farmCenterX"
          :y="layout.farmY + 30"
          text-anchor="middle"
          class="fill-gray-600 dark:fill-gray-300"
          font-size="12"
          font-weight="700"
          letter-spacing="1.1"
        >
          FARM CONTROLLER
        </text>
        <g>
          <title>{{ serviceStatusTooltip }}</title>
          <text
            :x="layout.farmCenterX"
            :y="layout.farmY + 53"
            text-anchor="middle"
            :class="serviceStatusClass"
            font-size="10"
            font-weight="600"
          >
            {{ serviceBadgeLabel }}
          </text>
        </g>

        <!-- Environment groups -->
        <g
          v-for="group in layout.groups"
          :key="group.key"
          @dragover="onGroupDragOver($event, group.key)"
          @dragleave="onGroupDragLeave($event, group.key)"
          @drop="onGroupDrop($event, group)"
        >
          <title>{{ group.title }}</title>
          <rect
            :x="group.x"
            :y="group.y"
            :width="group.width"
            :height="group.height"
            rx="14"
            fill="transparent"
            pointer-events="all"
          />
          <path
            :d="`M ${layout.busX} ${group.centerY} H ${group.x}`"
            class="fill-none stroke-gray-400 dark:stroke-gray-500"
            stroke-width="3"
            stroke-linecap="round"
          />
          <circle
            :cx="layout.busX"
            :cy="group.centerY"
            r="5"
            class="fill-gray-400 dark:fill-gray-500"
          />
          <rect
            :x="group.x"
            :y="group.y"
            :width="group.width"
            :height="group.height"
            rx="14"
            fill="none"
            stroke-width="1.5"
            stroke-dasharray="6 6"
            :class="
              dropTarget === group.key
                ? 'stroke-emerald-500 dark:stroke-emerald-400'
                : 'stroke-gray-300 dark:stroke-gray-700'
            "
          />
          <text
            :x="group.x + GROUP_PAD"
            :y="group.y + 22"
            class="fill-emerald-700 dark:fill-emerald-400"
            font-size="11"
            font-weight="700"
            letter-spacing="1"
          >
            {{ truncate(group.title, 28) }}
          </text>

          <g
            v-for="card in group.cards"
            :key="card.item.node.id"
            :class="isClickableCard(card.item) ? 'cursor-pointer' : ''"
            :role="isClickableCard(card.item) ? 'link' : undefined"
            :tabindex="isClickableCard(card.item) ? 0 : undefined"
            :aria-label="cardAriaLabel(card.item, group.title)"
            @click="onCardClick(card.item, group.environmentId)"
            @keydown.enter.prevent="onCardClick(card.item, group.environmentId)"
            @keydown.space.prevent="onCardClick(card.item, group.environmentId)"
          >
            <title>{{ cardTooltip(card.item) }}</title>
            <rect
              :x="card.x"
              :y="card.y"
              :width="CARD_W"
              :height="CARD_H"
              rx="10"
              stroke-width="1.5"
              class="fill-white stroke-gray-200 dark:fill-gray-900 dark:stroke-gray-700"
            />
            <g
              :transform="`translate(${card.x + 6} ${card.y + 11}) scale(${CAN_ICON_SCALE})`"
              :class="statusIconClass(card.item.node)"
              aria-hidden="true"
            >
              <CanChipGlyph />
            </g>
            <text
              :x="card.x + 24"
              :y="card.y + 22"
              class="fill-gray-600 dark:fill-gray-300"
              font-size="10"
            >
              {{ statusLabel(card.item.node) }}
            </text>
            <text
              :x="card.x + CARD_W - 12"
              :y="card.y + 22"
              text-anchor="end"
              class="fill-gray-500 dark:fill-gray-400"
              font-size="10"
            >
              Node Id: {{ card.item.node.node_id ?? '—' }}
            </text>
            <text
              :x="card.x + 12"
              :y="card.y + 43"
              class="fill-gray-900 dark:fill-gray-100"
              font-size="13"
              font-weight="600"
            >
              {{ truncate(nodeTitle(card.item.node), 27) }}
            </text>
            <text
              :x="card.x + 12"
              :y="card.y + 59"
              class="fill-gray-600 dark:fill-gray-300"
              font-size="10"
              font-weight="600"
            >
              {{ nodeTypeLabel(card.item.node.node_type) }}
            </text>
            <text
              v-if="card.item.node.name"
              :x="card.x + 12"
              :y="card.item.plant ? card.y + 75 : card.y + 76"
              class="fill-gray-500 dark:fill-gray-400"
              font-size="10"
            >
              {{ truncate(card.item.node.hardware_uid, 30) }}
            </text>
            <text
              v-if="card.item.plant"
              :x="card.x + 12"
              :y="card.item.node.name ? card.y + 90 : card.y + 76"
              class="fill-gray-500 dark:fill-gray-400"
              font-size="10"
            >
              {{ truncate(plantLabel(card.item.plant), 30) }}
            </text>
          </g>
        </g>
      </svg>
    </div>

    <div
      v-if="newNodes.length"
      class="mt-4 grid gap-4"
      :class="
        newEnvironmentNodes.length && newPlantNodes.length
          ? 'md:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]'
          : 'grid-cols-1'
      "
    >
      <section
        v-if="newEnvironmentNodes.length"
        class="rounded-md border border-gray-200 bg-gray-50/60 p-3 dark:border-gray-800 dark:bg-gray-800/30"
      >
        <h3 class="text-[11px] font-semibold tracking-wide text-amber-700 uppercase dark:text-amber-400">
          Environment Controllers
        </h3>
        <ul class="mt-2 grid grid-cols-2 gap-3">
          <NewNodeCard
            v-for="node in newEnvironmentNodes"
            :key="node.id"
            :node="node"
            :draggable="!busy"
            @dragstart="onCardDragStart($event, node)"
            @dragend="onCardDragEnd"
          />
        </ul>
      </section>
      <section
        v-if="newPlantNodes.length"
        class="rounded-md border border-gray-200 bg-gray-50/60 p-3 dark:border-gray-800 dark:bg-gray-800/30"
      >
        <h3 class="text-[11px] font-semibold tracking-wide text-amber-700 uppercase dark:text-amber-400">
          Plant Monitors
        </h3>
        <ul class="mt-2 grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
          <NewNodeCard
            v-for="node in newPlantNodes"
            :key="node.id"
            :node="node"
            :draggable="!busy"
            @dragstart="onCardDragStart($event, node)"
            @dragend="onCardDragEnd"
          />
        </ul>
      </section>
    </div>

    <section
      v-if="newStarterNodes.length"
      class="mt-4 rounded-md border border-amber-200 bg-amber-50/50 p-3 dark:border-amber-900/60 dark:bg-amber-950/20"
    >
      <h3 class="text-[11px] font-semibold tracking-wide text-amber-700 uppercase dark:text-amber-400">
        Starter firmware · configure in Nodes
      </h3>
      <ul class="mt-2 grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
        <NewNodeCard
          v-for="node in newStarterNodes"
          :key="node.id"
          :node="node"
          :draggable="false"
        />
      </ul>
    </section>
  </div>
</template>

<style scoped></style>
