<script setup lang="ts">
import { usePlantHistoryData } from '@/composables/usePlantHistoryData';
import { useDateFormatter } from '@/composables/useDateFormatter';
import { formatSoilMoisture } from '@/util/plantReadings';
import StageSummaryTable from '@/components/widgets/kinds/plant-history/parts/StageSummaryTable.vue';

defineOptions({ name: 'PlantHistoryBody' });

const props = defineProps<{
  plantId: number;
  cropId: number | null;
}>();

const {
  recordsNewestFirst: records,
  stageSummaries: stages,
} = usePlantHistoryData(
  () => props.plantId,
  () => props.cropId,
);

const { formatDate } = useDateFormatter();

function formatMeasurement(value: number | null | undefined, digits = 1): string {
  return value == null ? '—' : value.toFixed(digits);
}
</script>

<template>
  <div class="space-y-6 pt-4">
    <section>
      <h4 class="mb-2 text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
        Readings by stage
      </h4>
      <StageSummaryTable :stages="stages" />
    </section>
    <section>
      <h4 class="mb-2 text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
        History
      </h4>
      <p v-if="!records.length" class="text-xs text-gray-500 dark:text-gray-400">
        No persisted history for this plant yet.
      </p>
      <div v-else class="max-h-80 overflow-auto">
        <table class="table table-sm">
          <thead class="sticky top-0 bg-white dark:bg-gray-900">
            <tr>
              <th scope="col">Time</th>
              <th scope="col" class="text-right">Soil moisture</th>
              <th scope="col" class="text-right">Soil temp °C</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="record in records" :key="record.id ?? record.datetime">
              <td class="tabular-nums">{{ formatDate(record.datetime) }}</td>
              <td class="text-right tabular-nums">
                {{ formatSoilMoisture(record.soil_moisture) }}
              </td>
              <td class="text-right tabular-nums">
                {{ formatMeasurement(record.soil_temperature, 1) }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>
