import type { NodePublic } from '@/api/types.gen'

export function firmwareVersionLabel(node: NodePublic): string {
  return node.firmware_version != null ? `v${node.firmware_version}` : 'Not reported'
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
