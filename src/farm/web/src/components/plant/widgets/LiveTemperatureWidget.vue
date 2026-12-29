<script setup lang="ts">
import type { AlignedData } from 'uplot';
import type { LiveChartSeries } from '@/components/LiveChart.vue';
import LiveChart from '@/components/LiveChart.vue';
import type { ValueBand } from '@/components/charts/valueBandsPlugin';
import type { TimeRegion } from '@/components/charts/timeRegionsPlugin';

defineOptions({ name: 'LiveTemperatureWidget' });

defineProps<{
  chartData: AlignedData;
  series: LiveChartSeries[];
  bands: TimeRegion[];
  valueBands: ValueBand[];
  xRange: [number, number] | null;
}>();
</script>

<template>
  <div>
    <LiveChart
      :data="chartData"
      :series="series"
      :bands="bands"
      :value-bands="valueBands"
      :x-range="xRange"
      :max-height="200"
    />
  </div>
</template>
