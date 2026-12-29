<script setup lang="ts">
import type { AlignedData } from 'uplot';
import type { LiveChartSeries } from '@/components/LiveChart.vue';
import LiveChart from '@/components/LiveChart.vue';
import type { ValueBand } from '@/components/charts/valueBandsPlugin';
import type { TimeRegion } from '@/components/charts/timeRegionsPlugin';

defineOptions({ name: 'EnvironmentLiveChartWidget' });

withDefaults(defineProps<{
  chartData: AlignedData;
  series: LiveChartSeries[];
  valueBands: ValueBand[];
  xRange: [number, number] | null;
  bands?: TimeRegion[];
  maxHeight?: number;
}>(), {
  bands: () => [],
  maxHeight: 200,
});
</script>

<template>
  <div class="pt-4">
    <LiveChart
      :data="chartData"
      :series="series"
      :bands="bands"
      :value-bands="valueBands"
      :x-range="xRange"
      :max-height="maxHeight"
    />
  </div>
</template>
