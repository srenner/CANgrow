import type { AlignedData } from 'uplot';
import type {
  CanBusSummary,
  CanNodeStats,
  CropPublic,
  EnvironmentPublic,
  EnvironmentSnapshot,
  EnvironmentStageSchedulePublic,
  NodePublic,
  PlantPublic,
  SystemStatusPublic,
} from '@/api/types.gen';
import type { LiveChartSeries, LiveChartAxisRanges } from '@/components/LiveChart.vue';
import type { ValueBand } from '@/components/charts/valueBandsPlugin';
import type { TimeRegion } from '@/components/charts/timeRegionsPlugin';
import type { CanBusFrame } from '@/composables/useCanBusStream';
import type { DashboardTopic } from '@/composables/useDashboardLive';
import type { PlantHistoryRow, StageSummary } from '@/composables/usePlantHistoryData';
import type { PlantLiveReading } from '@/util/plantReadings';

export interface TargetRange {
  min: number;
  max: number;
}

/* environment */
export interface EnvironmentStatusData {
  environment: EnvironmentPublic;
  snapshot: EnvironmentSnapshot | null;
  node: NodePublic | null;
  plantCount: number;
  liveError: string | null;
}

export interface EnvironmentFullData {
  environment: EnvironmentPublic;
  plants: PlantPublic[];
  nodes: NodePublic[];
  plantSnapshots: Map<number, PlantLiveReading>;
  schedule: EnvironmentStageSchedulePublic | null;
  fullError: string | null;
}

/* environment live sensors */
export interface EnvironmentLiveSensorsStatusData {
  temperature: number | null;
  humidity: number | null;
}

export interface EnvironmentLiveSensorsFullData {
  temperatureChartData: AlignedData;
  temperatureSeries: LiveChartSeries[];
  temperatureBands: TimeRegion[];
  temperatureValueBands: ValueBand[];
  humidityChartData: AlignedData;
  humiditySeries: LiveChartSeries[];
  humidityValueBands: ValueBand[];
  xRange: [number, number] | null;
}

/* can bus */
export interface CanBusStatusData {
  nodes: NodePublic[] | null;
  systemStatus: SystemStatusPublic | null;
  systemStatusError: string | null;
  nodesError: string | null;
  summary: CanBusSummary | null;
  paused: boolean;
  unavailableMessage: string | null;
  summaryError: string | null;
}

export interface CanBusFullData extends CanBusStatusData {
  frames: CanBusFrame[];
  environments: EnvironmentPublic[];
  plants: PlantPublic[];
  crops: CropPublic[];
  refreshTopics: (topics: DashboardTopic[]) => void;
  togglePause: () => void;
  clearFrames: () => void;
}

/* node */
export interface NodeStatusData {
  node: NodePublic | null;
  stats: CanNodeStats | null;
  statsError: string | null;
  canUnavailable: string | null;
}

export interface NodeFullData extends NodeStatusData {
  missingNodeMessage?: string;
  linkedPlant: PlantPublic | null;
  linkedEnvironment: EnvironmentPublic | null;
  plantLocation: string;
  environments: EnvironmentPublic[];
  plantSortOrder: number;
  environmentSortOrder: number;
  frames: CanBusFrame[];
}

/* firmware */
export interface FirmwareData {
  nodes: NodePublic[];
}

/* plant summary */
export interface PlantSummaryStatusData {
  reading: PlantLiveReading | null;
  environment: EnvironmentPublic | null;
  environmentTemperature: number | null;
  environmentHumidity: number | null;
}

export interface PlantSummaryFullData extends PlantSummaryStatusData {
  plant: PlantPublic | null;
  node: NodePublic | null;
  environmentTemperatureRange: TargetRange | null;
  environmentHumidityRange: TargetRange | null;
}

/* plant live sensors */
export interface PlantLiveSensorsStatusData {
  latestEnvironmentTemperature: number | null;
  latestSoilTemperature: number | null;
  latestEnvironmentHumidity: number | null;
  latestSoilMoisture: number | null;
}

export interface PlantLiveSensorsFullData {
  temperatureChartData: AlignedData;
  temperatureSeries: LiveChartSeries[];
  temperatureBands: TimeRegion[];
  temperatureValueBands: ValueBand[];
  moistureChartData: AlignedData;
  moistureSeries: LiveChartSeries[];
  moistureValueBands: ValueBand[];
  moistureAxisRanges?: LiveChartAxisRanges;
  xRange: [number, number] | null;
}

/* plant history */
export interface PlantHistoryStatusData {
  count: number;
  stageCount: number;
}

export interface PlantHistoryFullData {
  records: PlantHistoryRow[];
  stages: StageSummary[];
}
