<script setup lang="ts">
import type { EnvironmentSnapshot, NodePublic } from '@/api/types.gen';
import CanNodeIcon from '@/components/CanNodeIcon.vue';

defineOptions({ name: 'EnvironmentStatus' });

defineProps<{
  snapshot?: EnvironmentSnapshot;
  node?: NodePublic | null;
  plantCount?: number;
}>();

function formatMeasurement(value: number | null | undefined, unit: string): string {
  return value == null ? '—' : `${value.toFixed(1)} ${unit}`;
}

function statusDotClass(value: boolean | null | undefined, onClass: string): string {
  return value ? onClass : 'bg-gray-300 dark:bg-gray-600';
}
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
    <CanNodeIcon :status="node?.status ?? null" :last-seen-at="node?.last_seen_at ?? null" size="sm" />
    <span class="inline-flex items-baseline gap-1.5">
      <span class="text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">Temp</span>
      <span class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
        {{ formatMeasurement(snapshot?.temperature, '°C') }}
      </span>
    </span>
    <span class="inline-flex items-baseline gap-1.5">
      <span class="text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">Humid</span>
      <span class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
        {{ formatMeasurement(snapshot?.humidity, '%') }}
      </span>
    </span>
    <span class="inline-flex items-center gap-1.5">
      <span class="text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">Light</span>
      <span class="inline-flex items-center gap-1.5 font-semibold text-gray-900 dark:text-gray-100">
        <span class="size-2 rounded-full" :class="statusDotClass(snapshot?.light_status, 'bg-amber-400')" aria-hidden="true"></span>
        {{ snapshot?.light_status == null ? '—' : snapshot.light_status ? 'On' : 'Off' }}
      </span>
    </span>
    <span class="inline-flex items-center gap-1.5">
      <span class="text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">Heat</span>
      <span class="inline-flex items-center gap-1.5 font-semibold text-gray-900 dark:text-gray-100">
        <span class="size-2 rounded-full" :class="statusDotClass(snapshot?.heat_status, 'bg-orange-500')" aria-hidden="true"></span>
        {{ snapshot?.heat_status == null ? '—' : snapshot.heat_status ? 'On' : 'Off' }}
      </span>
    </span>
    <span v-if="plantCount" class="text-xs text-gray-500 dark:text-gray-400">
      {{ plantCount }} {{ plantCount === 1 ? 'plant' : 'plants' }}
    </span>
  </div>
</template>
