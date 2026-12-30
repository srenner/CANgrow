<script setup lang="ts">
import type { AlignedData } from 'uplot';
import type { LiveChartSeries } from '@/components/LiveChart.vue';
import RateSlider from '@/components/ui/RateSlider.vue';
import type { ValueBand } from '@/components/charts/valueBandsPlugin';
import type { TimeRegion } from '@/components/charts/timeRegionsPlugin';
import { useFeedRate } from '@/composables/useFeedRate';
import EnvironmentLiveChart from '@/components/widgets/kinds/environment-live-sensors/parts/Chart.vue';

defineOptions({ name: 'EnvironmentLiveSensorsBody' });

defineProps<{
  temperatureChartData: AlignedData;
  temperatureSeries: LiveChartSeries[];
  temperatureBands: TimeRegion[];
  temperatureValueBands: ValueBand[];
  humidityChartData: AlignedData;
  humiditySeries: LiveChartSeries[];
  humidityValueBands: ValueBand[];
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
      <EnvironmentLiveChart
        :chart-data="temperatureChartData"
        :series="temperatureSeries"
        :bands="temperatureBands"
        :value-bands="temperatureValueBands"
        :x-range="xRange"
      />
    </section>
    <section>
      <h4 class="mb-2 text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
        Humidity
      </h4>
      <EnvironmentLiveChart
        :chart-data="humidityChartData"
        :series="humiditySeries"
        :value-bands="humidityValueBands"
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
