<script setup lang="ts">
import { computed, ref } from 'vue';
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
import { nodeConnectivity, nodeTypeLabel } from '@/util/nodes';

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
  centerX: number;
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
/** Empty environment-sized slots kept to the right of the bus for new environments. */
const EXTRA_ENVIRONMENT_SLOTS = 1;
const FARM_W = 160;
const FARM_H = 76;
const FARM_GAP = 36;
const BUS_Y = 140;
const GROUP_TOP = 180;

type BusStatus = 'online' | 'offline';

const STATUS_ICON_CLASS: Record<BusStatus, string> = {
  online: 'text-emerald-600 dark:text-emerald-400',
  offline: 'text-gray-400 dark:text-gray-500',
};
const CAN_ICON_SCALE = 14 / 24;

const activeNodes = computed(() => props.nodes.filter((node) => node.is_active));
const newNodes = computed(() =>
  activeNodes.value
    .filter((node) => node.status === 'discovered')
    .sort((a, b) => {
      const rank = (type: string) => (type === 'environment' ? 0 : 1);
      return rank(a.node_type) - rank(b.node_type);
    }),
);
const newEnvironmentNodes = computed(() =>
  newNodes.value.filter((node) => node.node_type === 'environment'),
);
const newPlantNodes = computed(() =>
  newNodes.value.filter((node) => node.node_type !== 'environment'),
);

const dragging = ref<{ id: number; nodeType: string } | null>(null);
const dropTarget = ref<string | null>(null);

type ServiceStatusTone = 'online' | 'offline' | 'checking';

const SERVICE_STATUS_CLASS: Record<ServiceStatusTone, string> = {
  online: 'fill-emerald-700 dark:fill-emerald-400',
  offline: 'fill-red-600 dark:fill-red-400',
  checking: 'fill-gray-500 dark:fill-gray-400',
};

const serviceBadge = computed<{ label: string; tone: ServiceStatusTone }>(() => {
  if (props.serviceStatusError) {
    return { label: 'Offline', tone: 'offline' };
  }
  const status = props.serviceStatus;
  if (!status) {
    return { label: 'Checking…', tone: 'checking' };
  }
  const mode = status.mode === 'mqtt' ? 'MQTT' : status.mode === 'http' ? 'HTTP' : '';
  if (status.online) {
    return {
      label: mode ? `Online · ${mode}` : 'Online',
      tone: 'online',
    };
  }
  if (status.can_connected === false) {
    return { label: 'Offline · CAN', tone: 'offline' };
  }
  return {
    label: mode ? `Offline · ${mode}` : 'Offline',
    tone: 'offline',
  };
});

const serviceStatusClass = computed(() => SERVICE_STATUS_CLASS[serviceBadge.value.tone]);

const serviceStatusTooltip = computed(() => {
  if (props.serviceStatusError) {
    return `Farm service unavailable: ${props.serviceStatusError}`;
  }
  const lastSeenAt = props.serviceStatus?.last_seen_at;
  if (lastSeenAt != null) {
    return `Farm service ${serviceBadge.value.label} · last heartbeat ${formatDateTime(lastSeenAt)}`;
  }
  return 'Waiting for the CAN service heartbeat';
});

function draggedNode(): NodePublic | null {
  if (!dragging.value) return null;
  return activeNodes.value.find((node) => node.id === dragging.value?.id) ?? null;
}

function onCardDragStart(event: DragEvent, node: NodePublic): void {
  if (props.busy) {
    event.preventDefault();
    return;
  }
  dragging.value = { id: node.id, nodeType: node.node_type };
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move';
    event.dataTransfer.setData('text/plain', node.hardware_uid);
  }
}

function onCardDragEnd(): void {
  dragging.value = null;
  dropTarget.value = null;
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

function busStatus(node: NodePublic): BusStatus {
  return nodeConnectivity(node.last_seen_at) === 'online' ? 'online' : 'offline';
}

function statusIconClass(node: NodePublic): string {
  return STATUS_ICON_CLASS[busStatus(node)];
}

function statusLabel(node: NodePublic): string {
  return busStatus(node) === 'online' ? 'Online' : 'Offline';
}

function isEnvironmentCard(item: DiagramItem): boolean {
  return item.node.node_type === 'environment';
}

function onCardClick(item: DiagramItem, environmentId: number): void {
  if (isEnvironmentCard(item)) openEnvironment(environmentId);
}

function openEnvironment(environmentId: number): void {
  void router.push(`/environment/${environmentId}`);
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
  const groupWidth = CARD_W + GROUP_PAD * 2;
  const count = groups.value.length;
  const totalGroupsWidth =
    count > 0 ? count * groupWidth + (count - 1) * GROUP_GAP : 0;
  const farmX = MARGIN;
  const farmY = BUS_Y - FARM_H / 2;
  const busStartX = farmX + FARM_W;
  const groupsMinX = busStartX + FARM_GAP;
  const reservedWidth = EXTRA_ENVIRONMENT_SLOTS * (groupWidth + GROUP_GAP);
  const width = Math.max(
    720,
    groupsMinX + totalGroupsWidth + reservedWidth + MARGIN,
  );
  const startX = groupsMinX;

  let cursorX = startX;
  const laidOutGroups: LaidOutGroup[] = groups.value.map((group) => {
    const x = cursorX;
    cursorX += groupWidth + GROUP_GAP;
    const height =
      GROUP_HEADER +
      group.items.length * CARD_H +
      (group.items.length - 1) * CARD_GAP +
      GROUP_PAD;
    return {
      ...group,
      x,
      y: GROUP_TOP,
      width: groupWidth,
      height,
      centerX: x + groupWidth / 2,
      cards: group.items.map((item, index) => ({
        item,
        x: x + GROUP_PAD,
        y: GROUP_TOP + GROUP_HEADER + index * (CARD_H + CARD_GAP),
      })),
    };
  });

  const maxGroupHeight = laidOutGroups.reduce(
    (max, group) => Math.max(max, group.height),
    0,
  );
  const contentBottom = Math.max(
    laidOutGroups.length ? GROUP_TOP + maxGroupHeight : 0,
    farmY + FARM_H,
  );
  const height = contentBottom + MARGIN;

  return {
    width,
    height,
    viewBox: `0 ${farmY} ${width} ${height - farmY}`,
    groups: laidOutGroups,
    farmX,
    farmY,
    farmCenterX: farmX + FARM_W / 2,
    busY: BUS_Y,
    busStartX,
    busEndX: width - MARGIN,
  };
});
</script>

<template>
  <section
    aria-labelledby="node-diagram-heading"
    class="rounded-lg border border-gray-200 bg-white p-4 shadow-sm dark:border-gray-800 dark:bg-gray-900"
  >
    <div class="flex flex-wrap items-baseline justify-between gap-2">
      <h2
        id="node-diagram-heading"
        class="text-sm font-semibold tracking-wide text-gray-600 uppercase dark:text-gray-300"
      >
        Control center
      </h2>
    </div>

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
          {{ serviceBadge.label }}.
        </desc>

        <!-- CAN bus: farm terminates the left end -->
        <path
          :d="`M ${layout.busStartX} ${layout.busY} H ${layout.busEndX}`"
          class="fill-none"
          :class="
            dropTarget === 'bus'
              ? 'stroke-amber-500 dark:stroke-amber-400'
              : 'stroke-emerald-600 dark:stroke-emerald-400'
          "
          stroke-width="3"
          stroke-linecap="round"
        />
        <text
          :x="layout.busEndX"
          :y="layout.busY - 8"
          text-anchor="end"
          class="fill-gray-500 dark:fill-gray-400"
          font-size="11"
        >
          {{ dropTarget === 'bus' ? 'Drop to create environment' : 'CAN bus' }}
        </text>
        <rect
          :x="layout.busStartX"
          :y="layout.busY - 18"
          :width="Math.max(1, layout.busEndX - layout.busStartX)"
          :height="36"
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
          class="fill-emerald-700 dark:fill-emerald-400"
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
            {{ serviceBadge.label }}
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
            :d="`M ${group.centerX} ${layout.busY} V ${group.y}`"
            class="fill-none stroke-emerald-600 dark:stroke-emerald-400"
            stroke-width="3"
            stroke-linecap="round"
          />
          <circle
            :cx="group.centerX"
            :cy="layout.busY"
            r="5"
            class="fill-emerald-600 dark:fill-emerald-400"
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
            :class="isEnvironmentCard(card.item) ? 'cursor-pointer' : ''"
            :role="isEnvironmentCard(card.item) ? 'link' : undefined"
            :tabindex="isEnvironmentCard(card.item) ? 0 : undefined"
            :aria-label="isEnvironmentCard(card.item) ? `Open environment ${group.title}` : undefined"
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
              class="fill-emerald-700 dark:fill-emerald-400"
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
  </section>
</template>

<style scoped></style>
