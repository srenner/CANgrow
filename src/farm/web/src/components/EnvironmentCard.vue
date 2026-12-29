<script setup lang="ts">
  import { computed } from 'vue';
  import { RouterLink, useRouter } from 'vue-router';
  import { ChevronRightIcon } from '@heroicons/vue/24/outline';
  import greenhouseIcon from '@/assets/ai/placeholder-greenhouse.svg?raw';
  import type {
    CropPublic,
    EnvironmentPublic,
    EnvironmentSnapshot,
    EnvironmentStageSchedulePublic,
    NodePublic,
    PlantPublic,
  } from '@/api/types.gen';
  import CanNodeIcon from '@/components/CanNodeIcon.vue';
  import LightScheduleBar from '@/components/LightScheduleBar.vue';

  const props = withDefaults(defineProps<{
    env: EnvironmentPublic;
    snapshot?: EnvironmentSnapshot;
    cropLabel?: string;
    node?: NodePublic | null;
    crops?: CropPublic[];
    plants?: PlantPublic[];
    schedule?: EnvironmentStageSchedulePublic | null;
    embedded?: boolean;
  }>(), {
    crops: () => [],
    plants: () => [],
    embedded: false,
  });
  const router = useRouter();

  const nodeStatus = computed(() => (props.node === null ? null : props.node?.status));

  const groupedCrops = computed(() =>
    props.crops.map((crop) => ({
      crop,
      plants: props.plants.filter((plant) => plant.crop_id === crop.id),
    })),
  );

  const ungroupedPlants = computed(() => {
    const cropIds = new Set(props.crops.map((crop) => crop.id));
    return props.plants.filter((plant) => plant.crop_id == null || !cropIds.has(plant.crop_id));
  });

  const hasContents = computed(() => groupedCrops.value.length > 0 || ungroupedPlants.value.length > 0);

  const todayLightBands = computed(() => {
    const schedule = props.schedule;
    const day = schedule?.active?.day;
    if (!schedule || day == null) return [];
    return (schedule.bands ?? []).filter((band) => band.kind === 'light' && band.day === day);
  });

  function goToEnvironment() {
    router.push('/environment/' + props.env.id);
  }

  function formatStatus(value: boolean | null | undefined): string {
    if (value == null) return '—';
    return value ? 'On' : 'Off';
  }

  function statusDotClass(value: boolean | null | undefined, onClass: string): string {
    return value ? onClass : 'bg-gray-300 dark:bg-gray-600';
  }

  function formatMeasurement(value: number | null | undefined, unit: string): string {
    return value == null ? '—' : `${value.toFixed(1)} ${unit}`;
  }
</script>

<template>
  <article
    :class="[
      'flex flex-col gap-4 sm:flex-row sm:items-center',
      embedded
        ? ''
        : 'rounded-lg border border-gray-200 bg-white p-4 shadow-sm transition hover:border-gray-300 hover:shadow-md dark:border-gray-800 dark:bg-gray-900 dark:hover:border-gray-700',
    ]"
  >
    <button
      v-if="!embedded"
      type="button"
      :aria-label="`View details for ${env.name}`"
      class="inline-flex size-24 shrink-0 cursor-pointer items-center justify-center rounded-md bg-gradient-to-br from-emerald-50 to-lime-100 text-emerald-700 ring-1 ring-emerald-200/70 ring-inset transition hover:from-emerald-100 hover:to-lime-200 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 focus-visible:ring-offset-2 dark:from-emerald-950/60 dark:to-lime-900/30 dark:text-emerald-300 dark:ring-emerald-900/60 dark:hover:from-emerald-900/70 dark:hover:to-lime-900/50 dark:focus-visible:ring-offset-gray-900 sm:size-20"
      @click="goToEnvironment"
    >
      <span class="[&_svg]:size-14 sm:[&_svg]:size-12" v-html="greenhouseIcon" aria-hidden="true"></span>
    </button>

    <div class="min-w-0 flex-1">
      <div class="flex flex-wrap items-center gap-x-3 gap-y-1">
        <h2 v-if="!embedded" class="truncate text-lg font-semibold text-gray-900 dark:text-gray-100">
          {{ env.name }}
        </h2>
      </div>

      <p v-if="env.descr" class="mt-1 line-clamp-2 text-sm text-gray-600 dark:text-gray-400">
        {{ env.descr }}
      </p>

      <slot name="contents">
        <div v-if="hasContents" class="mt-3 flex flex-wrap items-start gap-2">
          <div
            v-for="group in groupedCrops"
          :key="`crop-${group.crop.id}`"
          class="rounded-md border border-gray-200 bg-gray-50 px-2.5 py-1.5 dark:border-gray-800 dark:bg-gray-800/60"
        >
          <p class="text-xs font-semibold text-gray-900 dark:text-gray-100">
            {{ group.crop.name ?? `Crop ${group.crop.id}` }}
          </p>
          <div v-if="group.plants.length" class="mt-1 flex flex-wrap gap-1">
            <RouterLink
              v-for="plant in group.plants"
              :key="plant.id"
              :to="`/plant/${plant.id}`"
              :title="plant.species"
              class="rounded-full bg-emerald-50 px-2 py-0.5 text-xs text-emerald-700 hover:bg-emerald-100 dark:bg-emerald-950/40 dark:text-emerald-300 dark:hover:bg-emerald-900/50"
            >
              {{ plant.name }}
            </RouterLink>
          </div>
        </div>
        <div
          v-if="ungroupedPlants.length"
          class="rounded-md border border-gray-200 bg-gray-50 px-2.5 py-1.5 dark:border-gray-800 dark:bg-gray-800/60"
        >
          <p class="text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">
            In environment
          </p>
          <div class="mt-1 flex flex-wrap gap-1">
            <RouterLink
              v-for="plant in ungroupedPlants"
              :key="plant.id"
              :to="`/plant/${plant.id}`"
              :title="plant.species"
              class="rounded-full bg-emerald-50 px-2 py-0.5 text-xs text-emerald-700 hover:bg-emerald-100 dark:bg-emerald-950/40 dark:text-emerald-300 dark:hover:bg-emerald-900/50"
            >
              {{ plant.name }}
            </RouterLink>
          </div>
        </div>
        </div>
      </slot>

      <div v-if="todayLightBands.length" class="mt-3">
        <LightScheduleBar
          :bands="todayLightBands"
          :now-minute="schedule?.active?.minute ?? null"
          :label="`${env.name} 24-hour light schedule`"
          show-axis
          compact
        />
      </div>

      <dl v-if="!embedded" class="mt-3 flex flex-wrap items-baseline gap-x-6 gap-y-2 text-sm">
        <div class="flex items-center self-center">
          <CanNodeIcon :status="nodeStatus" :last-seen-at="props.node?.last_seen_at" size="sm" />
        </div>
        <div class="flex items-baseline gap-2">
          <dt class="text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">Temp</dt>
          <dd class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
            {{ formatMeasurement(snapshot?.temperature, '°C') }}
          </dd>
        </div>
        <div class="flex items-baseline gap-2">
          <dt class="text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">Humid</dt>
          <dd class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
            {{ formatMeasurement(snapshot?.humidity, '%') }}
          </dd>
        </div>
        <div class="flex items-center gap-2">
          <dt class="text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">Light</dt>
          <dd class="inline-flex items-center gap-1.5 font-semibold text-gray-900 dark:text-gray-100">
            <span
              class="size-2 rounded-full"
              :class="statusDotClass(snapshot?.light_status, 'bg-amber-400')"
              aria-hidden="true"
            ></span>
            {{ formatStatus(snapshot?.light_status) }}
          </dd>
        </div>
        <div class="flex items-center gap-2">
          <dt class="text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">Heat</dt>
          <dd class="inline-flex items-center gap-1.5 font-semibold text-gray-900 dark:text-gray-100">
            <span
              class="size-2 rounded-full"
              :class="statusDotClass(snapshot?.heat_status, 'bg-orange-500')"
              aria-hidden="true"
            ></span>
            {{ formatStatus(snapshot?.heat_status) }}
          </dd>
        </div>
      </dl>
    </div>

    <button
      v-if="!embedded"
      type="button"
      :aria-label="`View details for ${env.name}`"
      class="inline-flex shrink-0 cursor-pointer items-center gap-1 self-start rounded-md border border-gray-200 bg-gray-50 px-3 py-1.5 text-sm font-medium text-gray-700 transition hover:border-emerald-300 hover:bg-emerald-50 hover:text-emerald-800 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 focus-visible:ring-offset-2 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 dark:hover:border-emerald-700 dark:hover:bg-emerald-950/40 dark:hover:text-emerald-300 dark:focus-visible:ring-offset-gray-900 sm:self-center"
      @click="goToEnvironment"
    >
      Details
      <ChevronRightIcon class="size-4" aria-hidden="true" />
    </button>
  </article>
</template>

<style scoped></style>
