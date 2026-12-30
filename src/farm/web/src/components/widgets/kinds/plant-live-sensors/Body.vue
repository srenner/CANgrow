<script setup lang="ts">
import { computed } from 'vue';
import { usePlantLiveCharts } from '@/composables/usePlantLiveCharts';
import { useScheduleTargets } from '@/composables/useScheduleTargets';
import RateSlider from '@/components/ui/RateSlider.vue';
import { useFeedRate } from '@/composables/useFeedRate';
import MoistureChart from '@/components/widgets/kinds/plant-live-sensors/parts/MoistureChart.vue';
import TemperatureChart from '@/components/widgets/kinds/plant-live-sensors/parts/TemperatureChart.vue';

defineOptions({ name: 'PlantLiveSensorsBody' });

const props = defineProps<{
  plantId: number;
  environmentId: number | null;
  soilMoistureRange?: [number, number] | null;
}>();

const { activeTargets } = useScheduleTargets(() => props.environmentId);
const {
  plantLive,
  temperatureChartData,
  temperatureChartSeries,
  temperatureRelayBands: temperatureBands,
  temperatureValueBands,
  moistureChartData,
  moistureChartSeries,
  moistureValueBands,
  xRange,
} = usePlantLiveCharts(
  () => props.plantId,
  () => props.environmentId,
  activeTargets,
);

const moistureAxisRanges = computed(() => {
  let ranges: [number, number] | null = props.soilMoistureRange ?? null;
  if (!ranges) {
    let min = Infinity;
    let max = -Infinity;
    for (const reading of plantLive.items.value) {
      if (reading.soil_moisture == null) continue;
      min = Math.min(min, reading.soil_moisture);
      max = Math.max(max, reading.soil_moisture);
    }
    if (Number.isFinite(min) && Number.isFinite(max)) {
      const mid = (min + max) / 2;
      const halfSpan = Math.max((max - min) * 0.7, 100);
      ranges = [mid - halfSpan, mid + halfSpan];
    } else {
      ranges = [200, 2000];
    }
  }
  return { right: ranges };
});

const {
  feedRate,
  label: feedRateLabel,
  min: feedRateMin,
  max: feedRateMax,
  step: feedRateStep,
} = useFeedRate();
</script>

<template>
  <div class="space-y-4 pt-4">
    <section>
      <h4 class="mb-2 text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
        Temperature
      </h4>
      <TemperatureChart
        :chart-data="temperatureChartData"
        :series="temperatureChartSeries"
        :bands="temperatureBands"
        :value-bands="temperatureValueBands"
        :x-range="xRange"
      />
    </section>
    <section>
      <h4 class="mb-2 text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
        Moisture
      </h4>
      <MoistureChart
        :chart-data="moistureChartData"
        :series="moistureChartSeries"
        :value-bands="moistureValueBands"
        :axis-ranges="moistureAxisRanges"
        :x-range="xRange"
      />
    </section>
    <RateSlider
      v-model="feedRate"
      :min="feedRateMin"
      :max="feedRateMax"
      :step="feedRateStep"
      :label="feedRateLabel"
    />
  </div>
</template>
