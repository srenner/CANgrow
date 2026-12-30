<script setup lang="ts">
import type { PlantLiveSensorsFullData } from '@/components/widgets/data/types';
import RateSlider from '@/components/ui/RateSlider.vue';
import { useFeedRate } from '@/composables/useFeedRate';
import MoistureChart from '@/components/widgets/kinds/plant-live-sensors/parts/MoistureChart.vue';
import TemperatureChart from '@/components/widgets/kinds/plant-live-sensors/parts/TemperatureChart.vue';

defineOptions({ name: 'PlantLiveSensorsBody' });

defineProps<{
  data: PlantLiveSensorsFullData;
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
        :chart-data="data.temperatureChartData"
        :series="data.temperatureSeries"
        :bands="data.temperatureBands"
        :value-bands="data.temperatureValueBands"
        :x-range="data.xRange"
      />
    </section>
    <section>
      <h4 class="mb-2 text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
        Moisture
      </h4>
      <MoistureChart
        :chart-data="data.moistureChartData"
        :series="data.moistureSeries"
        :value-bands="data.moistureValueBands"
        :axis-ranges="data.moistureAxisRanges"
        :x-range="data.xRange"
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
