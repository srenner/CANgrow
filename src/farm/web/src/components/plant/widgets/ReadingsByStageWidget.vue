<script setup lang="ts">
import { useDateFormatter } from '@/composables/useDateFormatter';
import type { StageSummary } from '@/composables/usePlantHistoryData';
import { formatSoilMoisture } from '@/util/plantReadings';

defineOptions({ name: 'ReadingsByStageWidget' });

defineProps<{
  stages: StageSummary[];
}>();

const { formatDate } = useDateFormatter();

function formatMeasurement(value: number | null | undefined, digits = 1): string {
  return value == null ? '—' : value.toFixed(digits);
}
</script>

<template>
  <div class="overflow-auto pt-4">
    <p v-if="!stages.length" class="text-xs text-gray-500 dark:text-gray-400">
      No stage history yet.
    </p>
    <table v-else class="table table-sm">
      <thead>
        <tr>
          <th scope="col">Stage</th>
          <th scope="col">Period</th>
          <th scope="col" class="text-right">Readings</th>
          <th scope="col" class="text-right">Moisture (avg · min–max)</th>
          <th scope="col" class="text-right">Soil temp °C (avg · min–max)</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="stage in stages" :key="stage.id">
          <td class="font-medium">{{ stage.stageName }}</td>
          <td class="text-xs text-gray-500 dark:text-gray-400">
            {{ formatDate(stage.enteredAt) }} –
            {{ stage.leftAt != null ? formatDate(stage.leftAt) : 'now' }}
          </td>
          <td class="text-right tabular-nums">{{ stage.count }}</td>
          <td class="text-right tabular-nums">
            <template v-if="stage.moistureAvg != null">
              {{ formatSoilMoisture(stage.moistureAvg) }} ·
              {{ formatSoilMoisture(stage.moistureMin) }}–{{ formatSoilMoisture(stage.moistureMax) }}
            </template>
            <template v-else>—</template>
          </td>
          <td class="text-right tabular-nums">
            <template v-if="stage.temperatureAvg != null">
              {{ formatMeasurement(stage.temperatureAvg, 1) }} ·
              {{ formatMeasurement(stage.temperatureMin, 1) }}–{{ formatMeasurement(stage.temperatureMax, 1) }}
            </template>
            <template v-else>—</template>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
