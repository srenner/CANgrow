import type { NodePublic } from '@/api/types.gen'

export function firmwareVersionLabel(node: NodePublic): string {
  if (node.build_seq == null) return 'Not reported'
  const protocol = node.protocol_version != null ? node.protocol_version : '?'
  return `v${protocol}.${node.build_seq}`
}

export function protocolVersionLabel(node: NodePublic): string {
  return node.protocol_version != null ? `v${node.protocol_version}` : 'Not reported'
}

export function formatCanId(canId: number): string {
  return `0x${canId.toString(16).toUpperCase().padStart(8, '0')}`
}

export function formatFrameTime(ms: number): string {
  const date = new Date(ms)
  const hh = String(date.getHours()).padStart(2, '0')
  const mm = String(date.getMinutes()).padStart(2, '0')
  const ss = String(date.getSeconds()).padStart(2, '0')
  const millis = String(date.getMilliseconds()).padStart(3, '0')
  return `${hh}:${mm}:${ss}.${millis}`
}

export function formatAge(ageMs: number | null | undefined): string {
  if (ageMs == null) return '—'
  if (ageMs < 1000) return 'just now'
  if (ageMs < 60_000) return `${Math.floor(ageMs / 1000)}s ago`
  if (ageMs < 3_600_000) return `${Math.floor(ageMs / 60_000)}m ago`
  return `${Math.floor(ageMs / 3_600_000)}h ago`
}

export const CAN_BUS_BITRATE = 500_000
export const CAN_BUS_WINDOW_MS = 5_000
// Classic CAN base frame: 47 bits standard, 67 bits extended, plus 8 bits per payload byte.
const CAN_STANDARD_FRAME_BITS = 47
const CAN_EXTENDED_FRAME_BITS = 67
// Approximate worst-case bit stuffing overhead (a stuff bit after five identical bits).
const CAN_STUFFING_FACTOR = 1.2

export function estimateCanFrameBits(canId: number, dataHex: string): number {
  const dataBytes = Math.min(8, Math.floor(dataHex.length / 2))
  const baseBits = canId > 0x7ff ? CAN_EXTENDED_FRAME_BITS : CAN_STANDARD_FRAME_BITS
  return (baseBits + dataBytes * 8) * CAN_STUFFING_FACTOR
}

export function estimateCanBusUtilizationPercent(
  frames: ReadonlyArray<{ timestamp: number; can_id: number; data: string }>,
  framesPerSecond: number,
  nowMs: number,
): number {
  if (framesPerSecond <= 0) return 0
  const cutoff = nowMs - CAN_BUS_WINDOW_MS
  const recent = frames.filter((frame) => frame.timestamp >= cutoff)
  if (recent.length === 0) return 0
  const totalBits = recent.reduce(
    (sum, frame) => sum + estimateCanFrameBits(frame.can_id, frame.data),
    0,
  )
  const averageFrameBits = totalBits / recent.length
  const utilization = ((framesPerSecond * averageFrameBits) / CAN_BUS_BITRATE) * 100
  return Math.min(100, Math.max(0, utilization))
}
