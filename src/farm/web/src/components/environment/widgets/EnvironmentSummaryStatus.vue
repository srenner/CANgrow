<script setup lang="ts">
import { ClockIcon } from '@heroicons/vue/24/outline';
import type { EnvironmentHistoryPublic } from '@/api/types.gen';
import { useDateFormatter } from '@/composables/useDateFormatter';

defineOptions({ name: 'EnvironmentSummaryStatus' });

defineProps<{
  record: EnvironmentHistoryPublic | null;
}>();

const { formatDate } = useDateFormatter();

function statusLabel(value: boolean | null | undefined): string {
  if (value == null) return '—';
  return value ? 'On' : 'Off';
}

function formatValue(value: number | null | undefined, unit: string): string {
  return value == null ? '—' : `${value.toFixed(1)} ${unit}`;
}
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-gray-600 dark:text-gray-400">
    <span>Light {{ statusLabel(record?.light_status) }}</span>
    <span>Heat {{ statusLabel(record?.heat_status) }}</span>
    <span>Temp {{ formatValue(record?.temperature, '°C') }}</span>
    <span>Humid {{ formatValue(record?.humidity, '%') }}</span>
    <span
      v-if="record"
      class="inline-flex items-center gap-1 text-xs tabular-nums text-gray-500 dark:text-gray-400 sm:ml-auto"
    >
      <ClockIcon class="size-3.5" aria-hidden="true" />
      as of {{ formatDate(record.datetime) }}
    </span>
  </div>
</template>
