<script setup lang="ts">
import type { AlignedData } from 'uplot';
import type { LiveChartAxisRanges, LiveChartSeries } from '@/components/LiveChart.vue';
import RateSlider from '@/components/ui/RateSlider.vue';
import type { ValueBand } from '@/components/charts/valueBandsPlugin';
import type { TimeRegion } from '@/components/charts/timeRegionsPlugin';
import { useFeedRate } from '@/composables/useFeedRate';
import MoistureChart from '@/components/widgets/kinds/plant-live-sensors/parts/MoistureChart.vue';
import TemperatureChart from '@/components/widgets/kinds/plant-live-sensors/parts/TemperatureChart.vue';

defineOptions({ name: 'PlantLiveSensorsBody' });

defineProps<{
  temperatureChartData: AlignedData;
  temperatureSeries: LiveChartSeries[];
  temperatureBands: TimeRegion[];
  temperatureValueBands: ValueBand[];
  moistureChartData: AlignedData;
  moistureSeries: LiveChartSeries[];
  moistureValueBands: ValueBand[];
  moistureAxisRanges?: LiveChartAxisRanges;
  xRange: [number, number] | null;
}>();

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
        :series="temperatureSeries"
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
        :series="moistureSeries"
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
