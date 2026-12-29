<script setup lang="ts">
import type { AlignedData } from 'uplot';
import type { LiveChartAxisRanges, LiveChartSeries } from '@/components/LiveChart.vue';
import LiveChart from '@/components/LiveChart.vue';
import type { ValueBand } from '@/components/charts/valueBandsPlugin';

defineOptions({ name: 'LiveMoistureWidget' });

defineProps<{
  chartData: AlignedData;
  series: LiveChartSeries[];
  valueBands: ValueBand[];
  axisRanges?: LiveChartAxisRanges;
  xRange: [number, number] | null;
  latestEnvironmentHumidity: number | null;
  latestSoilMoisture: number | null;
}>();
</script>

<template>
  <div class="pt-4">
    <LiveChart
      :data="chartData"
      :series="series"
      :value-bands="valueBands"
      :axis-ranges="axisRanges"
      :x-range="xRange"
    />
  </div>
</template>
