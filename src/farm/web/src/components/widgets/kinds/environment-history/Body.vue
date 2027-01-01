<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import type { LiveChartSeries } from '@/components/LiveChart.vue';
import LiveChart from '@/components/LiveChart.vue';
import { useEnvironmentHistoryData } from '@/composables/useEnvironmentHistoryData';
import { useDateFormatter } from '@/composables/useDateFormatter';
import {
  buildRelayChartData,
  relayUtilization,
} from '@/util/relayHistory';

defineOptions({ name: 'EnvironmentHistoryBody' });

const props = defineProps<{
  environmentId: number;
}>();

const { records, recordsNewestFirst } = useEnvironmentHistoryData(
  () => props.environmentId,
);

const { formatDate } = useDateFormatter();

const relayAxisRanges: { left: [number, number] } = { left: [0, 1] };

function formatRelayState(value: number): string {
  if (value <= 0) return 'Off';
  if (value >= 1) return 'On';
  return '';
}

const relayChartSeries: LiveChartSeries[] = [
  {
    label: 'Light',
    axisLabel: 'State',
    colorVar: '--chart-relay-light',
    formatValue: formatRelayState,
    stepped: true,
  },
  {
    label: 'Heat',
    axisLabel: 'State',
    colorVar: '--chart-relay-heat',
    formatValue: formatRelayState,
    stepped: true,
  },
];

const chartRecords = computed(() =>
  [...records.value].sort((a, b) => a.datetime - b.datetime),
);
const relayChartData = computed(() => buildRelayChartData(chartRecords.value));
const lightUtilization = computed(() =>
  relayUtilization(records.value, 'light_status'),
);
const heatUtilization = computed(() =>
  relayUtilization(records.value, 'heat_status'),
);

// Render only the visible slice of the history table; mounting thousands of
// rows makes expanding and collapsing the widget janky.
const HISTORY_ROW_HEIGHT = 32;
const HISTORY_OVERSCAN_ROWS = 6;
const HISTORY_FALLBACK_VIEWPORT_HEIGHT = 320;

const historyScroll = ref<HTMLDivElement | null>(null);
const historyScrollTop = ref(0);
const historyViewportHeight = ref(HISTORY_FALLBACK_VIEWPORT_HEIGHT);
let historyResizeObserver: ResizeObserver | null = null;

function onHistoryScroll(): void {
  historyScrollTop.value = historyScroll.value?.scrollTop ?? 0;
}

function measureHistoryViewport(): void {
  const height = historyScroll.value?.clientHeight ?? 0;
  if (height > 0) historyViewportHeight.value = height;
}

onMounted(() => {
  measureHistoryViewport();
  if (historyScroll.value) {
    historyResizeObserver = new ResizeObserver(measureHistoryViewport);
    historyResizeObserver.observe(historyScroll.value);
  }
});

onBeforeUnmount(() => {
  historyResizeObserver?.disconnect();
  historyResizeObserver = null;
});

const historyRowRange = computed(() => {
  const total = recordsNewestFirst.value.length;
  const firstVisible = Math.floor(historyScrollTop.value / HISTORY_ROW_HEIGHT);
  const start = Math.min(
    total,
    Math.max(0, firstVisible - HISTORY_OVERSCAN_ROWS),
  );
  const visibleCount = Math.ceil(historyViewportHeight.value / HISTORY_ROW_HEIGHT);
  const end = Math.max(
    start,
    Math.min(total, firstVisible + visibleCount + HISTORY_OVERSCAN_ROWS),
  );
  return { start, end };
});

const visibleHistory = computed(() => {
  const { start, end } = historyRowRange.value;
  return recordsNewestFirst.value.slice(start, end);
});
const historyTopSpacer = computed(
  () => historyRowRange.value.start * HISTORY_ROW_HEIGHT,
);
const historyBottomSpacer = computed(() => {
  const { end } = historyRowRange.value;
  return Math.max(0, recordsNewestFirst.value.length - end) * HISTORY_ROW_HEIGHT;
});

function formatPercent(value: number | null): string {
  if (value == null) return '—';
  if (value > 0 && value < 1) return '<1%';
  return `${Math.round(value)}%`;
}

function formatMeasurement(value: number | null | undefined, digits = 1): string {
  return value == null ? '—' : value.toFixed(digits);
}

function formatStatus(value: boolean | null | undefined): string {
  return value == null ? '—' : value ? 'On' : 'Off';
}
</script>

<template>
  <div class="space-y-6 pt-4">
    <section>
      <h4 class="mb-2 text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
        Relay usage
      </h4>
      <p v-if="!records.length" class="text-xs text-gray-500 dark:text-gray-400">
        No relay history for this environment yet.
      </p>
      <template v-else>
        <div class="grid grid-cols-2 gap-3">
          <div class="rounded-lg border border-gray-200 p-3 dark:border-gray-800">
            <div class="flex items-center justify-between gap-2">
              <span class="flex items-center gap-1.5 text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
                <span class="size-2 rounded-full bg-[var(--chart-relay-light)]" aria-hidden="true"></span>
                Light
              </span>
              <span class="font-mono text-lg font-semibold tabular-nums">
                {{ formatPercent(lightUtilization.percent) }}
              </span>
            </div>
            <p class="mt-1 text-xs text-gray-500 dark:text-gray-400">
              {{ lightUtilization.onRecords }} of {{ lightUtilization.totalRecords }} recorded min on
            </p>
          </div>
          <div class="rounded-lg border border-gray-200 p-3 dark:border-gray-800">
            <div class="flex items-center justify-between gap-2">
              <span class="flex items-center gap-1.5 text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
                <span class="size-2 rounded-full bg-[var(--chart-relay-heat)]" aria-hidden="true"></span>
                Heat
              </span>
              <span class="font-mono text-lg font-semibold tabular-nums">
                {{ formatPercent(heatUtilization.percent) }}
              </span>
            </div>
            <p class="mt-1 text-xs text-gray-500 dark:text-gray-400">
              {{ heatUtilization.onRecords }} of {{ heatUtilization.totalRecords }} recorded min on
            </p>
          </div>
        </div>
        <div class="mt-3">
          <LiveChart
            :data="relayChartData"
            :series="relayChartSeries"
            :axis-ranges="relayAxisRanges"
            :max-height="180"
            empty-message="No relay history for this environment yet."
            aria-label="Relay state history chart"
          />
        </div>
      </template>
    </section>
    <section>
      <h4 class="mb-2 text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
        History
      </h4>
      <p v-if="!recordsNewestFirst.length" class="text-xs text-gray-500 dark:text-gray-400">
        No persisted history for this environment yet.
      </p>
      <div
        v-else
        ref="historyScroll"
        class="max-h-80 overflow-auto"
        @scroll.passive="onHistoryScroll"
      >
        <table class="table table-sm">
          <thead class="sticky top-0 bg-white dark:bg-gray-900">
            <tr>
              <th scope="col">Time</th>
              <th scope="col" class="text-right">Temp °C</th>
              <th scope="col" class="text-right">Humidity %</th>
              <th scope="col" class="text-right">Light</th>
              <th scope="col" class="text-right">Heat</th>
              <th scope="col" class="text-right">Gas</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="historyTopSpacer > 0" class="history-spacer" aria-hidden="true">
              <td colspan="6" :style="{ height: `${historyTopSpacer}px` }"></td>
            </tr>
            <tr
              v-for="record in visibleHistory"
              :key="record.id ?? record.datetime"
              class="history-row"
            >
              <td class="tabular-nums">{{ formatDate(record.datetime) }}</td>
              <td class="text-right tabular-nums">
                {{ formatMeasurement(record.temperature, 1) }}
              </td>
              <td class="text-right tabular-nums">
                {{ formatMeasurement(record.humidity, 1) }}
              </td>
              <td class="text-right">{{ formatStatus(record.light_status) }}</td>
              <td class="text-right">{{ formatStatus(record.heat_status) }}</td>
              <td class="text-right tabular-nums">
                {{ formatMeasurement(record.gas, 1) }}
              </td>
            </tr>
            <tr v-if="historyBottomSpacer > 0" class="history-spacer" aria-hidden="true">
              <td colspan="6" :style="{ height: `${historyBottomSpacer}px` }"></td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<style scoped>
.history-row {
  height: 2rem;
}

.history-row td {
  padding-top: 0.25rem;
  padding-bottom: 0.25rem;
  white-space: nowrap;
}

.history-spacer td {
  padding: 0;
  border: 0;
}
</style>
