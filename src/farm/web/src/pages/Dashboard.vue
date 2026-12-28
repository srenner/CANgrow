<script setup lang="ts">
import type { EnvironmentPublic } from '@/api/types.gen';
import ControlCenter from '@/components/control-center/ControlCenter.vue';
import EnvironmentCard from '@/components/EnvironmentCard.vue';
import { useDashboardData } from '@/composables/useDashboardData';
import { useServiceStatus } from '@/composables/useServiceStatus';

defineOptions({ name: 'Dashboard' });

const { status: serviceStatus, error: serviceStatusError } = useServiceStatus();

const {
  environments,
  crops,
  plants,
  snapshots,
  nodes,
  environmentContents,
  environmentSchedules,
  activeEnvironments,
  environmentError,
  liveError,
  actionBusy,
  actionError,
  placePlant,
  createEnvironment,
} = useDashboardData();

function nodeFor(env: EnvironmentPublic) {
  if (env.node_id == null) return null;
  return nodes.value.find((node) => node.id === env.node_id) ?? null;
}

function contentsFor(env: EnvironmentPublic) {
  return environmentContents.value.get(env.id);
}

function cropLabel(env: EnvironmentPublic): string | undefined {
  if (env.primary_crop_id == null) return undefined;
  const crop = crops.value.find((item) => item.id === env.primary_crop_id);
  return crop?.name ?? `Crop ${env.primary_crop_id}`;
}
</script>

<template>
  <div class="mx-auto w-full max-w-5xl space-y-4 px-4 py-6">
    <p v-if="environmentError" class="text-xs text-red-700 dark:text-red-300">
      {{ environmentError }}
    </p>
    <p v-if="liveError" class="text-xs text-amber-700 dark:text-amber-400">
      {{ liveError }}
    </p>

    <section
      v-if="activeEnvironments.length"
      aria-labelledby="active-environments-heading"
      class="space-y-3"
    >
      <h2
        id="active-environments-heading"
        class="text-sm font-semibold tracking-wide text-gray-600 uppercase dark:text-gray-300"
      >
        Environments
      </h2>
      <EnvironmentCard
        v-for="env in activeEnvironments"
        :key="env.id"
        :env="env"
        :snapshot="snapshots.get(env.id)"
        :crop-label="cropLabel(env)"
        :node="nodeFor(env)"
        :crops="contentsFor(env)?.crops ?? []"
        :plants="contentsFor(env)?.plants ?? []"
        :schedule="environmentSchedules.get(env.id) ?? null"
      />
    </section>

    <ControlCenter
      :nodes="nodes"
      :environments="environments"
      :plants="plants"
      :environment-contents="environmentContents"
      :service-status="serviceStatus"
      :service-status-error="serviceStatusError"
      :busy="actionBusy"
      :action-error="actionError"
      @place-plant="placePlant"
      @create-environment="createEnvironment"
    />
  </div>
</template>

<style scoped></style>
