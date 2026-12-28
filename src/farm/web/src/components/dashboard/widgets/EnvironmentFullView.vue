<script setup lang="ts">
import { computed } from 'vue';
import type { EnvironmentPublic } from '@/api/types.gen';
import EnvironmentCard from '@/components/EnvironmentCard.vue';
import {
  useDashboardLive,
  type DashboardTopic,
} from '@/composables/useDashboardLive';
import { buildEnvironmentContents } from '@/util/environmentContents';

defineOptions({ name: 'EnvironmentFullView' });

const props = defineProps<{
  environment: EnvironmentPublic;
}>();

const topics = computed<DashboardTopic[]>(() => [
  'snapshots',
  'nodes',
  'crops',
  'plants',
  `schedule:${props.environment.id}`,
]);

const { snapshots, nodes, crops, plants, schedules, errors } = useDashboardLive(topics);

const snapshot = computed(() => snapshots.value.get(props.environment.id));

const node = computed(() => {
  if (props.environment.node_id == null) return null;
  return nodes.value?.find((item) => item.id === props.environment.node_id) ?? null;
});

const contents = computed(() => {
  const map = buildEnvironmentContents(
    [props.environment],
    crops.value ?? [],
    plants.value ?? [],
  );
  return map.get(props.environment.id);
});

const cropLabel = computed(() => {
  if (props.environment.primary_crop_id == null) return undefined;
  const crop = crops.value?.find((item) => item.id === props.environment.primary_crop_id);
  return crop?.name ?? `Crop ${props.environment.primary_crop_id}`;
});

const schedule = computed(() => schedules.value.get(props.environment.id) ?? null);

const fullError = computed(
  () =>
    errors.value.snapshots ??
    errors.value.nodes ??
    errors.value.crops ??
    errors.value.plants ??
    errors.value[`schedule:${props.environment.id}`] ??
    null,
);
</script>

<template>
  <div>
    <p v-if="fullError" class="mb-2 text-xs text-amber-700 dark:text-amber-400">
      {{ fullError }}
    </p>
    <EnvironmentCard
      embedded
      :env="environment"
      :snapshot="snapshot"
      :crop-label="cropLabel"
      :node="node"
      :crops="contents?.crops ?? []"
      :plants="contents?.plants ?? []"
      :schedule="schedule"
    />
  </div>
</template>
