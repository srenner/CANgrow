<script setup lang="ts">
import DashboardWidgetIcon from '@/components/widgets/icons/DashboardWidgetIcon.vue';
import EnvironmentWidgetIcon from '@/components/widgets/icons/EnvironmentWidgetIcon.vue';
import NodesWidgetIcon from '@/components/widgets/icons/NodesWidgetIcon.vue';
import PlantWidgetIcon from '@/components/widgets/icons/PlantWidgetIcon.vue';
import type { WidgetKind } from '@/components/widgets/types';

defineOptions({ name: 'WidgetIcon' });

defineProps<{
  kind: WidgetKind;
}>();
</script>

<template>
  <DashboardWidgetIcon v-if="kind === 'can-bus'" :kind="kind" />
  <EnvironmentWidgetIcon
    v-else-if="kind === 'environment' || kind === 'environment-live-sensors' || kind === 'environment-history'"
    :kind="kind"
  />
  <NodesWidgetIcon
    v-else-if="kind === 'node' || kind === 'node-map' || kind === 'firmware'"
    :kind="kind"
  />
  <PlantWidgetIcon v-else :kind="kind" />
</template>
