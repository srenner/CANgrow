import { computed, toValue, type MaybeRefOrGetter } from 'vue';
import type { ActiveTargets, EnvironmentHistoryPublic } from '@/api/types.gen';
import type { LiveChartSeries } from '@/components/LiveChart.vue';
import type { ValueBand } from '@/components/charts/valueBandsPlugin';
import { useDarkMode } from '@/composables/useDarkMode';
import { useEnvironmentLiveFeed } from '@/composables/useEnvironmentLiveFeed';
import { useLiveChartData } from '@/composables/useLiveChartData';
import { lineBandColor } from '@/util/chartColors';
import { buildRelayBands } from '@/util/relayBands';
import {
  ALL_POINTS_BUCKET_MS,
  DEFAULT_BUCKET_MS,
  MAX_BUCKET_MS,
  MIN_BUCKET_MS,
  downsampleSeries,
} from '@/util/downsample';
import type { AlignedData } from 'uplot';

function expectedRange(
  target: number | null | undefined,
  tolerance: number | null | undefined,
): { min: number; max: number } | null {
  if (target == null || tolerance == null) return null;
  return { min: target - tolerance, max: target + tolerance };
}

/** Owns the environment live feed and both chart datasets with shared density. */
export function useEnvironmentLiveCharts(
  environmentId: MaybeRefOrGetter<number | null>,
  activeTargets: MaybeRefOrGetter<ActiveTargets | null>,
) {
  const live = useEnvironmentLiveFeed(environmentId);
  const { isDark } = useDarkMode();

  function toChartData(records: EnvironmentHistoryPublic[]): AlignedData {
    return [
      records.map((record) => record.datetime),
      records.map((record) => record.temperature ?? null),
      records.map((record) => record.humidity ?? null),
    ] as AlignedData;
  }

  const temperatureChartSeries: LiveChartSeries[] = [
    { label: 'Temperature', unit: '°C', axis: 'left' },
  ];

  const humidityChartSeries: LiveChartSeries[] = [
    { label: 'Humidity', unit: '%', colorVar: '--chart-line-2', axis: 'left' },
  ];

  const {
    plotDetail,
    bucketLabel,
    chartData,
    xRange,
    bucketMin,
    bucketMax,
    bucketStep,
  } = useLiveChartData<EnvironmentHistoryPublic>({
    records: live.items,
    getTime: (record) => record.datetime,
    toAlignedData: toChartData,
    downsample: downsampleSeries,
    density: {
      min: ALL_POINTS_BUCKET_MS,
      max: MAX_BUCKET_MS,
      step: MIN_BUCKET_MS,
      default: DEFAULT_BUCKET_MS,
    },
  });

  const temperatureChartData = computed<AlignedData>(() => {
    const [x, temperature] = chartData.value;
    return [x ?? [], temperature ?? []] as AlignedData;
  });

  const humidityChartData = computed<AlignedData>(() => {
    const [x, , humidity] = chartData.value;
    return [x ?? [], humidity ?? []] as AlignedData;
  });

  const targets = computed(() => toValue(activeTargets));
  const temperatureRange = computed(() =>
    expectedRange(
      targets.value?.target_temperature,
      targets.value?.temperature_tolerance,
    ),
  );
  const humidityRange = computed(() =>
    expectedRange(
      targets.value?.target_humidity,
      targets.value?.humidity_tolerance,
    ),
  );

  const relayBands = computed(() =>
    buildRelayBands(live.items.value, isDark.value),
  );

  const temperatureValueBands = computed<ValueBand[]>(() =>
    temperatureRange.value
      ? [{
          ...temperatureRange.value,
          color: lineBandColor('--chart-line', isDark.value),
          padding: 2,
        }]
      : [],
  );

  const humidityValueBands = computed<ValueBand[]>(() =>
    humidityRange.value
      ? [{
          ...humidityRange.value,
          color: lineBandColor('--chart-line-2', isDark.value),
          padding: 2,
        }]
      : [],
  );

  return {
    latestReading: live.latest,
    temperatureRange,
    humidityRange,
    temperatureChartData,
    temperatureChartSeries,
    temperatureValueBands,
    relayBands,
    humidityChartData,
    humidityChartSeries,
    humidityValueBands,
    plotDetail,
    bucketLabel,
    xRange,
    bucketMin,
    bucketMax,
    bucketStep,
  };
}
