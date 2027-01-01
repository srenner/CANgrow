<script setup lang="ts">
import { computed } from 'vue';
import { RouterLink } from 'vue-router';
import { ExclamationTriangleIcon } from '@heroicons/vue/24/outline';
import type { PlantPublic } from '@/api/types.gen';
import PlantGauges from '@/components/plant/PlantGauges.vue';
import type { PlantLiveReading } from '@/util/plantReadings';
import { connectivityMeta, type NodeConnectivityValue } from '@/util/nodes';

defineOptions({ name: 'PlantCard' });

const props = defineProps<{
  plant: PlantPublic;
  reading: PlantLiveReading | null;
  connectivity: NodeConnectivityValue;
}>();

const connectivity = computed(() => connectivityMeta(props.connectivity));
const connectivityLabel = computed(() => connectivity.value.label);
const connectivityDotClass = computed(() => {
  if (props.connectivity === 'online') return 'bg-emerald-500';
  if (props.connectivity === 'offline') return 'bg-red-500';
  return 'bg-gray-400';
});

const sensorFault = computed(() => props.reading?.sensor_fault === true);
const flowStalled = computed(() => props.reading?.flow_stalled === true);
const cardLabel = computed(() => `Open ${props.plant.name}, ${connectivityLabel.value}`);
</script>

<template>
  <RouterLink
    :to="`/plant/${plant.id}`"
    :title="cardLabel"
    :aria-label="cardLabel"
    class="group flex h-full min-w-0 flex-col gap-2 rounded-lg border border-gray-200 bg-white p-3 shadow-sm transition hover:border-emerald-300 hover:shadow-md focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 focus-visible:ring-offset-2 dark:border-gray-800 dark:bg-gray-900 dark:hover:border-emerald-700 dark:focus-visible:ring-offset-gray-900"
  >
    <span class="flex w-full min-w-0 flex-col items-center gap-1 text-center">
      <span class="max-w-full truncate text-sm leading-tight font-semibold text-gray-900 dark:text-gray-100">
        {{ plant.name }}
      </span>
      <span class="inline-flex items-center gap-1.5 text-[11px] leading-none text-gray-500 dark:text-gray-400">
        <span
          class="size-1.5 shrink-0 rounded-full"
          :class="connectivityDotClass"
          aria-hidden="true"
        ></span>
        {{ connectivityLabel }}
      </span>
    </span>

    <PlantGauges
      :plant="plant"
      :reading="reading"
      class="flex-1 py-1"
    />

    <span
      v-if="sensorFault || flowStalled"
      class="flex w-full shrink-0 flex-wrap items-center justify-center gap-1"
    >
      <span
        v-if="sensorFault"
        class="inline-flex items-center gap-1 rounded-full bg-amber-50 px-1.5 py-0.5 text-[10px] font-medium text-amber-800 dark:bg-amber-950/40 dark:text-amber-300"
      >
        <ExclamationTriangleIcon class="size-3" aria-hidden="true" />
        Fault
      </span>
      <span
        v-if="flowStalled"
        class="inline-flex items-center gap-1 rounded-full bg-amber-50 px-1.5 py-0.5 text-[10px] font-medium text-amber-800 dark:bg-amber-950/40 dark:text-amber-300"
      >
        <ExclamationTriangleIcon class="size-3" aria-hidden="true" />
        No water flow
      </span>
    </span>
  </RouterLink>
</template>

<style scoped></style>
