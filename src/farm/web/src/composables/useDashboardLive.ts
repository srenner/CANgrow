import {
  computed,
  onBeforeUnmount,
  onMounted,
  ref,
  toValue,
  watch,
  type MaybeRefOrGetter,
} from 'vue';
import type {
  CanBusSummary,
  CanNodeStats,
  CropPublic,
  EnvironmentPublic,
  EnvironmentSnapshot,
  EnvironmentStageSchedulePublic,
  NodePublic,
  PlantPublic,
  SystemStatusPublic,
} from '@/api/types.gen';
import {
  Crop as CropService,
  Environment as EnvironmentService,
  Live as LiveService,
  Node as NodeService,
  Plant as PlantService,
  System as SystemService,
} from '@/api/sdk.gen';
import {
  CAN_BUS_WS_URL,
  MAX_CAN_BUS_FRAMES,
  type CanBusFrame,
} from '@/composables/useCanBusStream';
import { apiErrorMessage } from '@/util/apiError';
import type { PlantLiveReading } from '@/util/plantReadings';
import { recordJsonBytes, recordTextBytes } from '@/composables/useDataRate';
import { API_HTTP_BASE, API_WS_BASE } from '@/util/apiBase';

export type DashboardStaticTopic =
  | 'environments'
  | 'plants'
  | 'crops'
  | 'nodes'
  | 'snapshots'
  | 'plant-snapshots'
  | 'system-status'
  | 'can-summary'
  | 'can-frames'
  | 'can-node-stats';
export type DashboardScheduleTopic = `schedule:${number}`;
export type DashboardTopic = DashboardStaticTopic | DashboardScheduleTopic;

export type LiveTransportMode = 'idle' | 'socket' | 'polling';

export const DASHBOARD_WS_URL = `${API_WS_BASE}/live/ws/dashboard`;
const RECONNECT_DELAY_MS = 2000;
const FALLBACK_POLL_INTERVAL_MS = 3000;
const SCHEDULE_PREFIX = 'schedule:';

const STATIC_TOPICS: DashboardStaticTopic[] = [
  'environments',
  'plants',
  'crops',
  'nodes',
  'snapshots',
  'plant-snapshots',
  'system-status',
  'can-summary',
  'can-frames',
  'can-node-stats',
];

const environments = ref<EnvironmentPublic[] | null>(null);
const plants = ref<PlantPublic[] | null>(null);
const crops = ref<CropPublic[] | null>(null);
const nodes = ref<NodePublic[] | null>(null);
const snapshots = ref<Map<number, EnvironmentSnapshot>>(new Map());
const plantSnapshots = ref<Map<number, PlantLiveReading>>(new Map());
const systemStatus = ref<SystemStatusPublic | null>(null);
const canSummary = ref<CanBusSummary | null>(null);
const canNodeStats = ref<Map<number, CanNodeStats>>(new Map());
const canFrames = ref<CanBusFrame[]>([]);
const canFramesRevision = ref(0);
const canFramesPaused = ref(false);
const schedules = ref<Map<number, EnvironmentStageSchedulePublic | null>>(new Map());
const errors = ref<Record<string, string | null>>({});
const transportMode = ref<LiveTransportMode>('idle');
const socketConnected = ref(false);
const fallbackCanConnected = ref(false);

const isConnected = computed(
  () => socketConnected.value || fallbackCanConnected.value,
);

const subscriptionCounts = new Map<string, number>();
const onceTopics = new Set<string>();

let syncScheduled = false;
let socket: WebSocket | null = null;
let socketReady = false;
let socketFailure = false;
let reconnectTimer: number | null = null;
let fallbackTimer: number | null = null;
let fallbackCanSocket: WebSocket | null = null;
let fallbackCanReconnectTimer: number | null = null;
let lifecycleInstalled = false;
const fallbackInFlight = new Set<string>();

function isDashboardTopic(value: string): value is DashboardTopic {
  if (STATIC_TOPICS.includes(value as DashboardStaticTopic)) return true;
  if (!value.startsWith(SCHEDULE_PREFIX)) return false;
  const suffix = value.slice(SCHEDULE_PREFIX.length);
  return suffix.length > 0 && /^\d+$/.test(suffix);
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function isCanBusFrame(value: unknown): value is CanBusFrame {
  if (!isRecord(value)) return false;
  return (
    typeof value.timestamp === 'number' &&
    (value.direction === 'rx' || value.direction === 'tx') &&
    typeof value.can_id === 'number' &&
    typeof value.data === 'string' &&
    typeof value.label === 'string' &&
    (value.summary === undefined || typeof value.summary === 'string') &&
    (value.node_record_id === undefined ||
      value.node_record_id === null ||
      typeof value.node_record_id === 'number')
  );
}

function scheduleSync(): void {
  if (syncScheduled) return;
  syncScheduled = true;
  queueMicrotask(() => {
    syncScheduled = false;
    syncTransport();
  });
}

function currentTopics(): DashboardTopic[] {
  const topics = new Set<string>();
  for (const [topic, count] of subscriptionCounts) {
    if (count > 0) topics.add(topic);
  }
  for (const topic of onceTopics) topics.add(topic);
  return Array.from(topics).filter(isDashboardTopic);
}

function setTopicError(topic: string, message: string | null): void {
  if ((errors.value[topic] ?? null) === message) return;
  errors.value = { ...errors.value, [topic]: message };
}

function setSchedule(environmentId: number, schedule: EnvironmentStageSchedulePublic | null): void {
  const next = new Map(schedules.value);
  next.set(environmentId, schedule);
  schedules.value = next;
}

function applyCanFrames(incoming: CanBusFrame[], replace: boolean): void {
  if (canFramesPaused.value) return;
  if (replace) {
    canFrames.value = incoming.slice(-MAX_CAN_BUS_FRAMES);
  } else {
    if (incoming.length === 0) return;
    canFrames.value.push(...incoming);
    if (canFrames.value.length > MAX_CAN_BUS_FRAMES) {
      canFrames.value.splice(0, canFrames.value.length - MAX_CAN_BUS_FRAMES);
    }
  }
  canFramesRevision.value += 1;
}

function applyTopicData(topic: DashboardTopic, data: unknown, initial: boolean): void {
  setTopicError(topic, null);
  if (topic === 'environments') {
    environments.value = Array.isArray(data) ? (data as EnvironmentPublic[]) : [];
  } else if (topic === 'plants') {
    plants.value = Array.isArray(data) ? (data as PlantPublic[]) : [];
  } else if (topic === 'crops') {
    crops.value = Array.isArray(data) ? (data as CropPublic[]) : [];
  } else if (topic === 'nodes') {
    nodes.value = Array.isArray(data) ? (data as NodePublic[]) : [];
  } else if (topic === 'snapshots') {
    const list = Array.isArray(data) ? (data as EnvironmentSnapshot[]) : [];
    snapshots.value = new Map(list.map((snapshot) => [snapshot.environment_id, snapshot]));
  } else if (topic === 'plant-snapshots') {
    const list = Array.isArray(data) ? (data as PlantLiveReading[]) : [];
    plantSnapshots.value = new Map(list.map((snapshot) => [snapshot.plant_id, snapshot]));
  } else if (topic === 'system-status') {
    systemStatus.value = isRecord(data) ? (data as unknown as SystemStatusPublic) : null;
  } else if (topic === 'can-summary') {
    canSummary.value = isRecord(data) ? (data as unknown as CanBusSummary) : null;
  } else if (topic === 'can-node-stats') {
    const list = Array.isArray(data) ? (data as CanNodeStats[]) : [];
    canNodeStats.value = new Map(list.map((stats) => [stats.node_record_id, stats]));
  } else if (topic === 'can-frames') {
    const list = Array.isArray(data) ? data.filter(isCanBusFrame) : [];
    applyCanFrames(list, initial);
  } else if (topic.startsWith(SCHEDULE_PREFIX)) {
    const environmentId = Number(topic.slice(SCHEDULE_PREFIX.length));
    if (Number.isFinite(environmentId)) {
      setSchedule(
        environmentId,
        isRecord(data) ? (data as unknown as EnvironmentStageSchedulePublic) : null,
      );
    }
  }

  if (onceTopics.delete(topic)) scheduleSync();
}

function handleSocketMessage(raw: unknown): void {
  let message: unknown;
  try {
    message = JSON.parse(String(raw));
  } catch {
    return;
  }
  if (!isRecord(message) || message.type !== 'topic') return;
  if (typeof message.topic !== 'string' || !isDashboardTopic(message.topic)) return;
  // Initial topic payloads are catch-up state for a new subscription, not
  // ongoing stream traffic, so they should not inflate the data-rate badge.
  if (message.initial !== true) recordTextBytes(raw);
  applyTopicData(message.topic, message.data, message.initial === true);
}

function applyFetchedTopic(topic: DashboardTopic, data: unknown): void {
  recordJsonBytes(data);
  applyTopicData(topic, data, true);
}

async function fetchTopic(topic: DashboardTopic): Promise<void> {
  if (topic === 'environments') {
    const { data, error } = await EnvironmentService.listEnvironments();
    if (error) throw error;
    applyFetchedTopic(topic, data ?? []);
  } else if (topic === 'plants') {
    const { data, error } = await PlantService.listPlants();
    if (error) throw error;
    applyFetchedTopic(topic, data ?? []);
  } else if (topic === 'crops') {
    const { data, error } = await CropService.listCrops();
    if (error) throw error;
    applyFetchedTopic(topic, data ?? []);
  } else if (topic === 'nodes') {
    const { data, error } = await NodeService.listNodes();
    if (error) throw error;
    applyFetchedTopic(topic, data ?? []);
  } else if (topic === 'snapshots') {
    const { data, error } = await LiveService.getLiveEnvironmentSnapshots();
    if (error) throw error;
    applyFetchedTopic(topic, data ?? []);
  } else if (topic === 'plant-snapshots') {
    const response = await fetch(`${API_HTTP_BASE}/live/plant-snapshots`);
    if (!response.ok) throw new Error(`Request failed (${response.status})`);
    applyFetchedTopic(topic, await response.json());
  } else if (topic === 'system-status') {
    const { data, error } = await SystemService.getSystemStatus();
    if (error) throw error;
    applyFetchedTopic(topic, data ?? null);
  } else if (topic === 'can-summary') {
    const { data, error } = await LiveService.getLiveCanBusSummary();
    if (error) throw error;
    applyFetchedTopic(topic, data ?? null);
  } else if (topic === 'can-node-stats') {
    const { data, error } = await LiveService.getLiveCanNodeStats();
    if (error) throw error;
    applyFetchedTopic(topic, data ?? []);
  } else if (topic === 'can-frames') {
    // Handled by the fallback CAN socket.
    return;
  } else if (topic.startsWith(SCHEDULE_PREFIX)) {
    const id = Number(topic.slice(SCHEDULE_PREFIX.length));
    const { data, error } = await EnvironmentService.getEnvironmentActiveSchedule({
      path: { id },
    });
    if (error) throw error;
    applyFetchedTopic(topic, data ?? null);
  }
}

function pollableTopics(): DashboardTopic[] {
  return currentTopics().filter((topic) => topic !== 'can-frames');
}

function fallbackError(topic: DashboardTopic): string {
  if (topic.startsWith(SCHEDULE_PREFIX)) return 'Schedule unavailable';
  if (topic === 'can-summary') return 'CAN bus summary unavailable';
  if (topic === 'can-node-stats') return 'Per-node CAN statistics unavailable';
  if (topic === 'system-status') return 'Failed to load farm service status';
  if (topic === 'snapshots') return 'Failed to load live readings';
  if (topic === 'plant-snapshots') return 'Failed to load plant readings';
  if (topic === 'nodes') return 'Failed to load nodes';
  if (topic === 'environments') return 'Unable to load environments.';
  return 'Live data unavailable';
}

function pollFallbackTopics(): void {
  if (typeof document !== 'undefined' && document.hidden) return;
  for (const topic of pollableTopics()) {
    if (fallbackInFlight.has(topic)) continue;
    fallbackInFlight.add(topic);
    void fetchTopic(topic)
      .catch((err: unknown) => setTopicError(topic, apiErrorMessage(err, fallbackError(topic))))
      .finally(() => fallbackInFlight.delete(topic));
  }
}

function closeFallbackCanSocket(): void {
  if (fallbackCanReconnectTimer !== null) {
    window.clearTimeout(fallbackCanReconnectTimer);
    fallbackCanReconnectTimer = null;
  }
  if (fallbackCanSocket !== null) {
    const ws = fallbackCanSocket;
    fallbackCanSocket = null;
    ws.onopen = null;
    ws.onmessage = null;
    ws.onerror = null;
    ws.onclose = null;
    ws.close();
  }
  fallbackCanConnected.value = false;
}

function fallbackActive(): boolean {
  return socketFailure && currentTopics().length > 0;
}

function ensureFallbackCanSocket(): void {
  if (!fallbackActive()) return;
  if (!currentTopics().includes('can-frames')) return;
  if (fallbackCanSocket !== null) return;
  if (typeof document !== 'undefined' && document.hidden) return;

  const ws = new WebSocket(CAN_BUS_WS_URL);
  fallbackCanSocket = ws;
  let replaceOnNextMessage = true;

  ws.onopen = () => {
    if (fallbackCanSocket !== ws) return;
    fallbackCanConnected.value = true;
  };
  ws.onmessage = (event: MessageEvent) => {
    if (fallbackCanSocket !== ws) return;
    if (!replaceOnNextMessage) recordTextBytes(event.data);
    try {
      const payload: unknown = JSON.parse(String(event.data));
      if (!Array.isArray(payload)) return;
      const incoming = payload.filter(isCanBusFrame);
      applyCanFrames(incoming, replaceOnNextMessage);
      replaceOnNextMessage = false;
    } catch {
      // Ignore malformed frames; the fallback stream keeps running.
    }
  };
  ws.onerror = () => {
    ws.close();
  };
  ws.onclose = () => {
    if (fallbackCanSocket !== ws) return;
    fallbackCanSocket = null;
    fallbackCanConnected.value = false;
    if (!fallbackActive() || !currentTopics().includes('can-frames')) return;
    if (typeof document !== 'undefined' && document.hidden) return;
    fallbackCanReconnectTimer = window.setTimeout(() => {
      fallbackCanReconnectTimer = null;
      ensureFallbackCanSocket();
    }, RECONNECT_DELAY_MS);
  };
}

function ensureFallbackRunning(): void {
  if (!socketFailure || currentTopics().length === 0) return;
  if (typeof document !== 'undefined' && document.hidden) return;
  transportMode.value = 'polling';
  pollFallbackTopics();
  if (fallbackTimer === null && pollableTopics().length > 0) {
    fallbackTimer = window.setInterval(pollFallbackTopics, FALLBACK_POLL_INTERVAL_MS);
  }
  ensureFallbackCanSocket();
}

function stopFallback(): void {
  if (fallbackTimer !== null) {
    window.clearInterval(fallbackTimer);
    fallbackTimer = null;
  }
  closeFallbackCanSocket();
}

function clearReconnect(): void {
  if (reconnectTimer !== null) {
    window.clearTimeout(reconnectTimer);
    reconnectTimer = null;
  }
}

function scheduleReconnect(): void {
  if (reconnectTimer !== null) return;
  if (typeof document !== 'undefined' && document.hidden) return;
  if (currentTopics().length === 0) return;
  reconnectTimer = window.setTimeout(() => {
    reconnectTimer = null;
    if (typeof document !== 'undefined' && document.hidden) return;
    if (currentTopics().length === 0 || socket !== null) return;
    openSocket();
  }, RECONNECT_DELAY_MS);
}

function closeSocket(): void {
  if (socket !== null) {
    const ws = socket;
    socket = null;
    ws.onopen = null;
    ws.onmessage = null;
    ws.onerror = null;
    ws.onclose = null;
    ws.close();
  }
  socketReady = false;
  socketConnected.value = false;
}

function sendSetTopics(): void {
  if (!socket || socket.readyState !== WebSocket.OPEN) return;
  socket.send(JSON.stringify({ type: 'set_topics', topics: currentTopics() }));
}

function handleSocketFailure(): void {
  socket = null;
  socketReady = false;
  socketConnected.value = false;
  if (typeof document !== 'undefined' && document.hidden) {
    transportMode.value = 'idle';
    return;
  }
  if (currentTopics().length === 0) {
    transportMode.value = 'idle';
    return;
  }
  socketFailure = true;
  ensureFallbackRunning();
  scheduleReconnect();
}

function openSocket(): void {
  if (socket !== null) return;
  if (typeof document !== 'undefined' && document.hidden) return;
  if (currentTopics().length === 0) return;

  let ws: WebSocket;
  try {
    ws = new WebSocket(DASHBOARD_WS_URL);
  } catch {
    handleSocketFailure();
    return;
  }
  socket = ws;

  ws.onopen = () => {
    if (socket !== ws) return;
    socketReady = true;
    socketConnected.value = true;
    socketFailure = false;
    transportMode.value = 'socket';
    clearReconnect();
    stopFallback();
    ws.send(JSON.stringify({ type: 'set_topics', topics: currentTopics() }));
  };
  ws.onmessage = (event: MessageEvent) => {
    if (socket !== ws) return;
    handleSocketMessage(event.data);
  };
  ws.onerror = () => {
    if (socket !== ws) return;
    try {
      ws.close();
    } catch {
      // onclose handles the failure path.
    }
  };
  ws.onclose = () => {
    if (socket !== ws) return;
    handleSocketFailure();
  };
}

function handleVisibilityChange(): void {
  if (typeof document !== 'undefined' && document.hidden) {
    closeSocket();
    stopFallback();
    clearReconnect();
    socketFailure = false;
    transportMode.value = 'idle';
    return;
  }
  socketFailure = false;
  clearReconnect();
  syncTransport();
}

function installLifecycle(): void {
  if (lifecycleInstalled || typeof document === 'undefined') return;
  lifecycleInstalled = true;
  document.addEventListener('visibilitychange', handleVisibilityChange);
}

function syncTransport(): void {
  const topics = currentTopics();
  if (topics.length === 0) {
    closeSocket();
    stopFallback();
    clearReconnect();
    socketFailure = false;
    transportMode.value = 'idle';
    return;
  }
  if (typeof document !== 'undefined' && document.hidden) {
    closeSocket();
    stopFallback();
    clearReconnect();
    transportMode.value = 'idle';
    return;
  }
  installLifecycle();
  if (socket !== null) {
    if (socketReady) sendSetTopics();
    if (socketFailure) ensureFallbackRunning();
    return;
  }
  if (socketFailure) {
    ensureFallbackRunning();
    scheduleReconnect();
    return;
  }
  openSocket();
}

function refreshTopics(topics: DashboardTopic[]): void {
  const wanted = topics.filter((topic) => currentTopics().includes(topic));
  if (wanted.length === 0) return;
  if (socketReady && socket !== null) {
    socket.send(JSON.stringify({ type: 'refresh', topics: wanted }));
    return;
  }
  if (socketFailure) {
    for (const topic of wanted) {
      if (topic === 'can-frames') continue;
      void fetchTopic(topic).catch((err: unknown) =>
        setTopicError(topic, apiErrorMessage(err, fallbackError(topic))),
      );
    }
  }
}

function setCanFramesPaused(value: boolean): void {
  canFramesPaused.value = value;
}

function toggleCanFramesPaused(): void {
  canFramesPaused.value = !canFramesPaused.value;
}

function clearCanFrames(): void {
  canFrames.value = [];
  canFramesRevision.value += 1;
}

function toTopicArray(input: MaybeRefOrGetter<DashboardTopic[]>): DashboardTopic[] {
  const value = toValue(input);
  if (!Array.isArray(value)) return [];
  return Array.from(new Set(value.filter((topic) => isDashboardTopic(topic))));
}

function sharedState() {
  return {
    environments,
    plants,
    crops,
    nodes,
    snapshots,
    plantSnapshots,
    systemStatus,
    canSummary,
    canNodeStats,
    canFrames,
    canFramesRevision,
    canFramesPaused,
    schedules,
    errors,
    transportMode,
    isConnected,
  };
}

export function useDashboardLive(topics: MaybeRefOrGetter<DashboardTopic[]> = []) {
  let active = false;
  let registered: DashboardTopic[] = [];

  function setRegistered(next: DashboardTopic[]): boolean {
    const nextSet = new Set(next);
    const currentSet = new Set(registered);
    let changed = false;
    for (const topic of currentSet) {
      if (!nextSet.has(topic)) {
        const count = (subscriptionCounts.get(topic) ?? 1) - 1;
        if (count <= 0) subscriptionCounts.delete(topic);
        else subscriptionCounts.set(topic, count);
        changed = true;
      }
    }
    for (const topic of nextSet) {
      if (!currentSet.has(topic)) {
        subscriptionCounts.set(topic, (subscriptionCounts.get(topic) ?? 0) + 1);
        changed = true;
      }
    }
    registered = next;
    return changed;
  }

  watch(
    () => toTopicArray(topics),
    (next) => {
      if (!active) return;
      if (setRegistered(next)) scheduleSync();
    },
  );

  onMounted(() => {
    active = true;
    if (setRegistered(toTopicArray(topics))) scheduleSync();
  });

  onBeforeUnmount(() => {
    if (!active) return;
    active = false;
    if (setRegistered([])) scheduleSync();
  });

  return {
    ...sharedState(),
    refreshTopics,
    setCanFramesPaused,
    toggleCanFramesPaused,
    clearCanFrames,
  };
}

export function useDashboardInventory() {
  onMounted(() => {
    const inventoryTopics: DashboardTopic[] = ['environments', 'plants', 'crops'];
    const requested: DashboardTopic[] = [];
    for (const topic of inventoryTopics) {
      // Persistent widget subscriptions already receive fresh initial state
      // when the socket opens; otherwise fetch the inventory once and release.
      if (!subscriptionCounts.has(topic)) {
        onceTopics.add(topic);
        requested.push(topic);
      }
    }
    if (requested.length === 0) return;
    scheduleSync();
  });

  const loaded = computed(
    () => environments.value !== null && plants.value !== null && crops.value !== null,
  );

  return {
    environments,
    plants,
    crops,
    loaded,
    errors,
  };
}
