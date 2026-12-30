import { onBeforeUnmount, ref } from 'vue';
import { API_WS_BASE } from '@/util/apiBase';

export interface CanBusFrame {
  timestamp: number;
  direction: 'rx' | 'tx';
  can_id: number;
  data: string;
  label: string;
  summary?: string;
  node_record_id?: number | null;
}

export const MAX_CAN_BUS_FRAMES = 400;
export const CAN_BUS_WS_URL = `${API_WS_BASE}/live/ws/can-bus`;
const RECONNECT_DELAY_MS = 2000;

function isCanBusFrame(value: unknown): value is CanBusFrame {
  if (typeof value !== 'object' || value === null) return false;
  const frame = value as Record<string, unknown>;
  return (
    typeof frame.timestamp === 'number' &&
    (frame.direction === 'rx' || frame.direction === 'tx') &&
    typeof frame.can_id === 'number' &&
    typeof frame.data === 'string' &&
    typeof frame.label === 'string' &&
    (frame.summary === undefined || typeof frame.summary === 'string') &&
    (frame.node_record_id === undefined ||
      frame.node_record_id === null ||
      typeof frame.node_record_id === 'number')
  );
}

/** Lazily connects to the live CAN bus stream while the caller keeps it active. */
export function useCanBusStream(
  url: string = CAN_BUS_WS_URL,
  maxFrames: number = MAX_CAN_BUS_FRAMES,
) {
  const frames = ref<CanBusFrame[]>([]);
  const revision = ref(0);
  const connected = ref(false);
  const paused = ref(false);

  let socket: WebSocket | null = null;
  let reconnectTimer: number | null = null;
  let active = false;

  function append(incoming: CanBusFrame[]): void {
    if (paused.value || incoming.length === 0) return;
    frames.value.push(...incoming);
    if (frames.value.length > maxFrames) {
      frames.value.splice(0, frames.value.length - maxFrames);
    }
    revision.value += 1;
  }

  function clear(): void {
    frames.value = [];
    revision.value += 1;
  }

  function open(): void {
    if (!active) return;
    const ws = new WebSocket(url);
    socket = ws;
    ws.onopen = () => {
      if (socket !== ws) return;
      connected.value = true;
    };
    ws.onmessage = (event: MessageEvent) => {
      if (socket !== ws) return;
      try {
        const payload: unknown = JSON.parse(String(event.data));
        if (!Array.isArray(payload)) return;
        append(payload.filter(isCanBusFrame));
      } catch {
        // Ignore malformed frames; the stream keeps running.
      }
    };
    ws.onerror = () => {
      ws.close();
    };
    ws.onclose = () => {
      if (socket !== ws) return;
      socket = null;
      connected.value = false;
      if (active) {
        reconnectTimer = window.setTimeout(open, RECONNECT_DELAY_MS);
      }
    };
  }

  function connect(): void {
    if (active) return;
    active = true;
    open();
  }

  function disconnect(): void {
    active = false;
    if (reconnectTimer !== null) {
      window.clearTimeout(reconnectTimer);
      reconnectTimer = null;
    }
    if (socket !== null) {
      const ws = socket;
      socket = null;
      ws.onopen = null;
      ws.onmessage = null;
      ws.onerror = null;
      ws.onclose = null;
      ws.close();
    }
    connected.value = false;
  }

  function togglePause(): void {
    paused.value = !paused.value;
  }

  onBeforeUnmount(disconnect);

  return { frames, revision, connected, paused, connect, disconnect, clear, togglePause };
}
