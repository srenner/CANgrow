<script setup lang="ts">
import { useEnvironmentHistoryData } from '@/composables/useEnvironmentHistoryData';
import { useDateFormatter } from '@/composables/useDateFormatter';

defineOptions({ name: 'EnvironmentHistoryBody' });

const props = defineProps<{
  environmentId: number;
}>();

const { recordsNewestFirst: records } = useEnvironmentHistoryData(
  () => props.environmentId,
);

const { formatDate } = useDateFormatter();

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
        History
      </h4>
      <p v-if="!records.length" class="text-xs text-gray-500 dark:text-gray-400">
        No persisted history for this environment yet.
      </p>
      <div v-else class="max-h-80 overflow-auto">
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
            <tr v-for="record in records" :key="record.id ?? record.datetime">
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
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>
