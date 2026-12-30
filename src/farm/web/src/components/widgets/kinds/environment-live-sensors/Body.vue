<script setup lang="ts">
import RateSlider from '@/components/ui/RateSlider.vue';
import { useEnvironmentLiveCharts } from '@/composables/useEnvironmentLiveCharts';
import { useFeedRate } from '@/composables/useFeedRate';
import { useScheduleTargets } from '@/composables/useScheduleTargets';
import EnvironmentLiveChart from '@/components/widgets/kinds/environment-live-sensors/parts/Chart.vue';

defineOptions({ name: 'EnvironmentLiveSensorsBody' });

const props = defineProps<{
  environmentId: number;
}>();

const { activeTargets } = useScheduleTargets(() => props.environmentId);
const {
  temperatureChartData,
  temperatureChartSeries,
  relayBands: temperatureBands,
  temperatureValueBands,
  humidityChartData,
  humidityChartSeries,
  humidityValueBands,
  xRange,
} = useEnvironmentLiveCharts(() => props.environmentId, activeTargets);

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
        :series="temperatureChartSeries"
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
        :series="humidityChartSeries"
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
