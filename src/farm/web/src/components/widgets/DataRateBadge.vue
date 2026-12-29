<script setup lang="ts">
import { computed } from 'vue';
import { useDataRate } from '@/composables/useDataRate';

defineOptions({ name: 'DataRateBadge' });

const { dataRateBytesPerSecond } = useDataRate();

function formatDataRate(bytesPerSecond: number): string {
  if (bytesPerSecond <= 0) return '0 B/s';
  if (bytesPerSecond < 1024) return `${Math.round(bytesPerSecond)} B/s`;
  if (bytesPerSecond < 1024 * 1024) return `${(bytesPerSecond / 1024).toFixed(1)} KB/s`;
  return `${(bytesPerSecond / (1024 * 1024)).toFixed(1)} MB/s`;
}

const formatted = computed(() => formatDataRate(dataRateBytesPerSecond.value));
</script>

<template>
  <span
    class="inline-flex items-center rounded-full border border-gray-200 bg-white px-2.5 py-0.5 text-[11px] font-medium tabular-nums text-gray-500 shadow-sm dark:border-gray-800 dark:bg-gray-900 dark:text-gray-400"
    title="Data received over the last 5 seconds"
  >
    {{ formatted }}
  </span>
</template>
