import { computed, toValue, type MaybeRefOrGetter } from 'vue';
import type { ActiveTargets, EnvironmentHistoryPublic } from '@/api/types.gen';
import type { LiveChartSeries } from '@/components/LiveChart.vue';
import type { ValueBand } from '@/components/charts/valueBandsPlugin';
import { useDarkMode } from '@/composables/useDarkMode';
import { useEnvironmentLiveFeed } from '@/composables/useEnvironmentLiveFeed';
import { useLiveChartData } from '@/composables/useLiveChartData';
import { usePlantLiveFeed } from '@/composables/usePlantLiveFeed';
import { lineBandColor } from '@/util/chartColors';
import { buildRelayBands } from '@/util/relayBands';
import {
  ALL_POINTS_BUCKET_MS,
  DEFAULT_BUCKET_MS,
  MAX_BUCKET_MS,
  MIN_BUCKET_MS,
} from '@/util/downsample';
import type { PlantLiveReading } from '@/util/plantReadings';
import type { AlignedData } from 'uplot';

export type PlantChartPoint = Pick<
  PlantLiveReading,
  'datetime' | 'soil_moisture' | 'soil_temperature'
> & {
  environment_temperature: number | null;
  environment_humidity: number | null;
};

function nearestEnvironmentReading(
  records: EnvironmentHistoryPublic[],
  datetime: number,
): EnvironmentHistoryPublic | null {
  if (!records.length) return null;
  let lo = 0;
  let hi = records.length - 1;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if ((records[mid]?.datetime ?? 0) < datetime) lo = mid + 1;
    else hi = mid;
  }
  const candidates = [records[lo], records[lo - 1]].filter(
    (record): record is EnvironmentHistoryPublic => record != null,
  );
  let best: EnvironmentHistoryPublic | null = null;
  for (const candidate of candidates) {
    if (!best || Math.abs(candidate.datetime - datetime) < Math.abs(best.datetime - datetime)) {
      best = candidate;
    }
  }
  if (!best || Math.abs(best.datetime - datetime) > 5000) return null;
  return best;
}

function expectedRange(
  target: number | null | undefined,
  tolerance: number | null | undefined,
): { min: number; max: number } | null {
  if (target == null || tolerance == null) return null;
  return { min: target - tolerance, max: target + tolerance };
}

function downsamplePlantReadings(
  records: PlantChartPoint[],
  bucketMs: number,
): PlantChartPoint[] {
  if (bucketMs <= 0) return records;
  const result: PlantChartPoint[] = [];
  let lastBucket = -1;
  for (const record of records) {
    const bucket = Math.floor(record.datetime / bucketMs);
    if (bucket !== lastBucket) {
      result.push(record);
      lastBucket = bucket;
    }
  }
  return result;
}

/** Owns the plant/environment live feeds and both aligned live chart datasets. */
export function usePlantLiveCharts(
  plantId: MaybeRefOrGetter<number | null>,
  environmentId: MaybeRefOrGetter<number | null>,
  activeTargets: MaybeRefOrGetter<ActiveTargets | null>,
) {
  const plantLive = usePlantLiveFeed(plantId);
  const environmentLive = useEnvironmentLiveFeed(environmentId);
  const { isDark } = useDarkMode();

  const latestPlantReading = computed(() => plantLive.latest.value);
  const latestEnvironmentTemperature = computed(
    () => environmentLive.latest.value?.temperature ?? null,
  );
  const latestEnvironmentHumidity = computed(
    () => environmentLive.latest.value?.humidity ?? null,
  );

  const chartRecords = computed<PlantChartPoint[]>(() => {
    const environmentRecords = environmentLive.items.value;
    return plantLive.items.value
      .map((record) => {
        const environmentRecord = nearestEnvironmentReading(
          environmentRecords,
          record.datetime,
        );
        return {
          datetime: record.datetime,
          soil_moisture: record.soil_moisture,
          soil_temperature: record.soil_temperature,
          environment_temperature: environmentRecord?.temperature ?? null,
          environment_humidity: environmentRecord?.humidity ?? null,
        };
      })
      .sort((a, b) => a.datetime - b.datetime);
  });

  function toChartData(records: PlantChartPoint[]): AlignedData {
    return [
      records.map((record) => record.datetime),
      records.map((record) => record.environment_temperature ?? null),
      records.map((record) => record.soil_temperature ?? null),
      records.map((record) => record.soil_moisture ?? null),
      records.map((record) => record.environment_humidity ?? null),
    ] as AlignedData;
  }

  const temperatureChartSeries: LiveChartSeries[] = [
    { label: 'Environment temperature', unit: '°C', colorVar: '--chart-line-3', axis: 'left' },
    { label: 'Soil temperature', unit: '°C', colorVar: '--chart-line', axis: 'left' },
  ];

  const moistureChartSeries: LiveChartSeries[] = [
    { label: 'Environment humidity', unit: '%', colorVar: '--chart-line-3', axis: 'left' },
    { label: 'Soil moisture', colorVar: '--chart-line-2', axis: 'right' },
  ];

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

  const temperatureRelayBands = computed(() =>
    buildRelayBands(environmentLive.items.value, isDark.value),
  );

  const temperatureValueBands = computed<ValueBand[]>(() =>
    temperatureRange.value
      ? [{
          ...temperatureRange.value,
          color: lineBandColor('--chart-line-3', isDark.value),
          padding: 2,
        }]
      : [],
  );

  const moistureValueBands = computed<ValueBand[]>(() =>
    humidityRange.value
      ? [{
          ...humidityRange.value,
          color: lineBandColor('--chart-line-3', isDark.value),
          padding: 2,
        }]
      : [],
  );

  const {
    plotDetail,
    bucketLabel,
    chartData,
    xRange,
    bucketMin,
    bucketMax,
    bucketStep,
  } = useLiveChartData<PlantChartPoint>({
    records: chartRecords,
    getTime: (record) => record.datetime,
    toAlignedData: toChartData,
    downsample: downsamplePlantReadings,
    density: {
      min: ALL_POINTS_BUCKET_MS,
      max: MAX_BUCKET_MS,
      step: MIN_BUCKET_MS,
      default: DEFAULT_BUCKET_MS,
    },
  });

  const temperatureChartData = computed<AlignedData>(() => {
    const [x, environmentTemperature, soilTemperature] = chartData.value;
    return [x ?? [], environmentTemperature ?? [], soilTemperature ?? []] as AlignedData;
  });

  const moistureChartData = computed<AlignedData>(() => {
    const [x, , , soilMoisture, environmentHumidity] = chartData.value;
    return [x ?? [], environmentHumidity ?? [], soilMoisture ?? []] as AlignedData;
  });

  return {
    plantLive,
    environmentLive,
    latestPlantReading,
    latestEnvironmentTemperature,
    latestEnvironmentHumidity,
    temperatureChartData,
    temperatureChartSeries,
    temperatureRelayBands,
    temperatureValueBands,
    moistureChartData,
    moistureChartSeries,
    moistureValueBands,
    plotDetail,
    bucketLabel,
    xRange,
    bucketMin,
    bucketMax,
    bucketStep,
  };
}
