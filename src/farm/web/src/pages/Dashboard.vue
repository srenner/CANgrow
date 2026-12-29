<script setup lang="ts">
import { computed } from 'vue';
import CanBusTerminal from '@/components/dashboard/widgets/CanBusTerminal.vue';
import NodeMapFullView from '@/components/dashboard/widgets/NodeMapFullView.vue';
import EnvironmentFullView from '@/components/dashboard/widgets/EnvironmentFullView.vue';
import CanBusStatus from '@/components/dashboard/widgets/CanBusStatus.vue';
import EnvironmentStatus from '@/components/dashboard/widgets/EnvironmentStatus.vue';
import NodeMapStatus from '@/components/dashboard/widgets/NodeMapStatus.vue';
import WidgetIcon from '@/components/dashboard/widgets/WidgetIcon.vue';
import {
  CAN_BUS_WIDGET,
  NODE_MAP_WIDGET,
  environmentWidget,
  type DashboardWidget,
} from '@/components/dashboard/widgets/registry';
import EntityIcon from '@/components/ui/EntityIcon.vue';
import PageTitle from '@/components/ui/PageTitle.vue';
import DataRateBadge from '@/components/widgets/DataRateBadge.vue';
import WidgetBoard from '@/components/widgets/WidgetBoard.vue';
import { useDashboardInventory } from '@/composables/useDashboardLive';
import { DASHBOARD_LAYOUT_STORAGE_KEY } from '@/composables/useWidgetLayout';
import { buildEnvironmentContents } from '@/util/environmentContents';

defineOptions({ name: 'DashboardPage' });

const {
  environments,
  plants,
  crops,
  loaded: dataLoaded,
  errors,
} = useDashboardInventory();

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

const widgets = computed<DashboardWidget[]>(() => [
  ...activeEnvironments.value.map(environmentWidget),
  NODE_MAP_WIDGET,
  CAN_BUS_WIDGET,
]);
</script>

<template>
  <div class="mx-auto w-full max-w-5xl space-y-4 px-4 py-6">
    <PageTitle title="Dashboard">
      <template #leading>
        <EntityIcon kind="dashboard" />
      </template>
      <template #actions>
        <DataRateBadge />
      </template>
    </PageTitle>
    <p v-if="inventoryError" class="text-xs text-red-700 dark:text-red-300">
      {{ inventoryError }}
    </p>

    <WidgetBoard
      :widgets="widgets"
      :scope-key="DASHBOARD_LAYOUT_STORAGE_KEY"
      :reconcile-ready="dataLoaded"
    >
      <template #icon="{ widget }">
        <WidgetIcon :kind="widget.kind" />
      </template>
      <template #status="{ widget }">
        <EnvironmentStatus
          v-if="widget.kind === 'environment'"
          :environment="widget.environment"
        />
        <NodeMapStatus v-else-if="widget.kind === 'node-map'" />
        <CanBusStatus v-else />
      </template>

      <template #default="{ widget }">
        <EnvironmentFullView
          v-if="widget.kind === 'environment'"
          :environment="widget.environment"
        />
        <NodeMapFullView v-else-if="widget.kind === 'node-map'" />
        <CanBusTerminal v-else />
      </template>
    </WidgetBoard>
  </div>
</template>

<style scoped></style>
