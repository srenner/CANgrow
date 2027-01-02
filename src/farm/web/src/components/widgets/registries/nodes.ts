import type { EnvironmentPublic, NodePublic, PlantPublic } from '@/api/types.gen';
import type {
  CanBusWidget,
  FirmwareWidget,
  NodeMapWidget,
  NodeWidget,
} from '@/components/widgets/types';

export const NODES_LAYOUT_STORAGE_KEY = 'cangrow.nodes.v1';

export interface NodeWidgetContext {
  plantLocation: string;
  environments: EnvironmentPublic[];
  plantSortOrder: number;
  environmentSortOrder: number;
}

export function nodeWidget(
  node: NodePublic,
  linkedPlant: PlantPublic | null,
  linkedEnvironment: EnvironmentPublic | null,
  context?: NodeWidgetContext,
): NodeWidget {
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
      : undefined;
  return {
    id: `node:${node.id}`,
    kind: 'node',
    title: node.name || node.hardware_uid,
    defaultState: 'full',
    primaryLink,
    node,
    linkedPlant,
    linkedEnvironment,
    plantLocation: context?.plantLocation,
    environments: context?.environments,
    plantSortOrder: context?.plantSortOrder,
    environmentSortOrder: context?.environmentSortOrder,
  };
}

export const NODE_MAP_WIDGET: NodeMapWidget = {
  id: 'nodes-node-map',
  kind: 'node-map',
  title: 'Node map',
  defaultState: 'full',
};

export const CAN_BUS_WIDGET: CanBusWidget = {
  id: 'nodes-can-bus',
  kind: 'can-bus',
  title: 'CAN bus',
  defaultState: 'full',
};

export const FIRMWARE_WIDGET: FirmwareWidget = {
  id: 'nodes-firmware',
  kind: 'firmware',
  title: 'Firmware',
  defaultState: 'full',
};

export type NodesBoardWidget = NodeWidget | NodeMapWidget | CanBusWidget | FirmwareWidget;
