<script setup lang="ts">
import { useDateFormatter } from '@/composables/useDateFormatter';
import type { PlantHistoryStageSummary } from '@/api/types.gen';
import { formatSoilMoisture } from '@/util/plantReadings';

defineOptions({ name: 'StageSummaryTable' });

defineProps<{
  stages: PlantHistoryStageSummary[];
}>();

const { formatDate } = useDateFormatter();

function formatMeasurement(value: number | null | undefined, digits = 1): string {
  return value == null ? '—' : value.toFixed(digits);
}
</script>

<template>
  <div class="overflow-auto">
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
          <td class="font-medium">{{ stage.stage_name ?? 'Stage' }}</td>
          <td class="text-xs text-gray-500 dark:text-gray-400">
            {{ formatDate(stage.entered_at) }} –
            {{ stage.left_at != null ? formatDate(stage.left_at) : 'now' }}
          </td>
          <td class="text-right tabular-nums">{{ stage.sample_minutes }}</td>
          <td class="text-right tabular-nums">
            <template v-if="stage.soil_moisture_avg != null">
              {{ formatSoilMoisture(stage.soil_moisture_avg) }} ·
              {{ formatSoilMoisture(stage.soil_moisture_min) }}–{{ formatSoilMoisture(stage.soil_moisture_max) }}
            </template>
            <template v-else>—</template>
          </td>
          <td class="text-right tabular-nums">
            <template v-if="stage.soil_temperature_avg != null">
              {{ formatMeasurement(stage.soil_temperature_avg, 1) }} ·
              {{ formatMeasurement(stage.soil_temperature_min, 1) }}–{{ formatMeasurement(stage.soil_temperature_max, 1) }}
            </template>
            <template v-else>—</template>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
