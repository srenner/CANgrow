<script setup lang="ts">
import { computed } from 'vue';
import CanBusBody from '@/components/widgets/kinds/can-bus/Body.vue';
import EnvironmentBody from '@/components/widgets/kinds/environment/Body.vue';
import CanBusStatus from '@/components/widgets/kinds/can-bus/Status.vue';
import EnvironmentStatus from '@/components/widgets/kinds/environment/Status.vue';
import DashboardWidgetIcon from '@/components/widgets/icons/DashboardWidgetIcon.vue';
import {
  CAN_BUS_WIDGET,
  environmentWidget,
  type DashboardWidget,
} from '@/components/widgets/registries/dashboard';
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
        <DashboardWidgetIcon :kind="widget.kind" />
      </template>
      <template #status="{ widget }">
        <EnvironmentStatus
          v-if="widget.kind === 'environment'"
          :environment="widget.environment"
        />
        <CanBusStatus v-else />
      </template>

      <template #default="{ widget }">
        <EnvironmentBody
          v-if="widget.kind === 'environment'"
          :environment="widget.environment"
        />
        <CanBusBody v-else />
      </template>
    </WidgetBoard>
  </div>
</template>

<style scoped></style>
