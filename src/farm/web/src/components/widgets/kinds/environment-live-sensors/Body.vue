<script setup lang="ts">
import { computed } from 'vue';
import RateSlider from '@/components/ui/RateSlider.vue';
import type { EnvironmentLiveSensorsFullData } from '@/components/widgets/data/types';
import { useFeedRate } from '@/composables/useFeedRate';
import EnvironmentLiveChart from '@/components/widgets/kinds/environment-live-sensors/parts/Chart.vue';

defineOptions({ name: 'EnvironmentLiveSensorsBody' });

const props = defineProps<{
  data: EnvironmentLiveSensorsFullData;
}>();

const temperatureChartData = computed(() => props.data.temperatureChartData);
const temperatureSeries = computed(() => props.data.temperatureSeries);
const temperatureBands = computed(() => props.data.temperatureBands);
const temperatureValueBands = computed(() => props.data.temperatureValueBands);
const humidityChartData = computed(() => props.data.humidityChartData);
const humiditySeries = computed(() => props.data.humiditySeries);
const humidityValueBands = computed(() => props.data.humidityValueBands);
const xRange = computed(() => props.data.xRange);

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
