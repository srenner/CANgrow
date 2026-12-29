import type { EnvironmentPublic, NodePublic, PlantPublic } from '@/api/types.gen'
import type { BoardWidget } from '@/components/widgets/types'

export type NodesWidgetKind = 'node' | 'can-bus' | 'can-traffic' | 'firmware'

export const NODES_LAYOUT_STORAGE_KEY = 'cangrow.nodes.v1'

export interface NodeBoardWidget extends BoardWidget {
  kind: 'node'
  node: NodePublic
}

export interface CanBusBoardWidget extends BoardWidget {
  id: 'nodes-can-bus'
  kind: 'can-bus'
}

export interface CanTrafficBoardWidget extends BoardWidget {
  id: 'nodes-can-traffic'
  kind: 'can-traffic'
}

export interface FirmwareBoardWidget extends BoardWidget {
  id: 'nodes-firmware'
  kind: 'firmware'
}

export type NodesBoardWidget =
  | NodeBoardWidget
  | CanBusBoardWidget
  | CanTrafficBoardWidget
  | FirmwareBoardWidget

export function nodeWidget(
  node: NodePublic,
  linkedPlant: PlantPublic | null,
  linkedEnvironment: EnvironmentPublic | null,
): NodeBoardWidget {
  const primaryLink = linkedPlant
    ? {
        to: `/plant/${linkedPlant.id}`,
        ariaLabel: `View details for ${linkedPlant.name}`,
      }
    : linkedEnvironment
      ? {
          to: `/environment/${linkedEnvironment.id}`,
          ariaLabel: `View details for ${linkedEnvironment.name}`,
        }
      : undefined
  return {
    id: `node:${node.id}`,
    kind: 'node',
    title: node.name || node.hardware_uid,
    defaultState: 'full',
    primaryLink,
    node,
  }
}

export const CAN_BUS_WIDGET: CanBusBoardWidget = {
  id: 'nodes-can-bus',
  kind: 'can-bus',
  title: 'CAN bus',
  defaultState: 'full',
}

export const CAN_TRAFFIC_WIDGET: CanTrafficBoardWidget = {
  id: 'nodes-can-traffic',
  kind: 'can-traffic',
  title: 'CAN traffic',
  defaultState: 'status',
}

export const FIRMWARE_WIDGET: FirmwareBoardWidget = {
  id: 'nodes-firmware',
  kind: 'firmware',
  title: 'Firmware',
  defaultState: 'full',
}
