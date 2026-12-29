<script setup lang="ts">
import { computed, nextTick, ref } from 'vue';
import { useRoute } from 'vue-router';
import { CheckIcon, PencilIcon, XMarkIcon } from '@heroicons/vue/24/outline';
import { Environment as EnvironmentService } from '@/api/sdk.gen';
import CanNodeIcon from '@/components/CanNodeIcon.vue';
import ChartDensitySlider from '@/components/charts/ChartDensitySlider.vue';
import EnvironmentLiveChartWidget from '@/components/environment/widgets/EnvironmentLiveChartWidget.vue';
import EnvironmentLiveValueStatus from '@/components/environment/widgets/EnvironmentLiveValueStatus.vue';
import EnvironmentSummaryStatus from '@/components/environment/widgets/EnvironmentSummaryStatus.vue';
import EnvironmentSummaryWidget from '@/components/environment/widgets/EnvironmentSummaryWidget.vue';
import EnvironmentWidgetIcon from '@/components/environment/widgets/EnvironmentWidgetIcon.vue';
import StageScheduleStatus from '@/components/environment/widgets/StageScheduleStatus.vue';
import StageScheduleWidget from '@/components/environment/widgets/StageScheduleWidget.vue';
import {
  ENVIRONMENT_WIDGETS,
  LIVE_HUMIDITY_WIDGET_ID,
  LIVE_TEMPERATURE_WIDGET_ID,
} from '@/components/environment/widgets/registry';
import PrimaryCropDialog from '@/components/PrimaryCropDialog.vue';
import DataRateBadge from '@/components/widgets/DataRateBadge.vue';
import WidgetBoard from '@/components/widgets/WidgetBoard.vue';
import type { WidgetState } from '@/composables/useWidgetLayout';
import { useEnvironmentLiveCharts } from '@/composables/useEnvironmentLiveCharts';
import { useEnvironmentPage } from '@/composables/useEnvironmentPage';
import { useEnvironmentSchedule } from '@/composables/useEnvironmentSchedule';
import { apiErrorMessage } from '@/util/apiError';

const route = useRoute();
const id = computed(() => Number.parseInt(route.params.id as string, 10));
const scopeKey = computed(() => `cangrow.environment.v1:${id.value}`);

const {
  environment,
  node,
  crops,
  environmentCrops,
  loading,
  error,
} = useEnvironmentPage(id);

const schedule = useEnvironmentSchedule(id);
const charts = useEnvironmentLiveCharts(id, schedule.activeTargets);

const assignmentOpen = ref(false);
const assigningPrimaryCrop = ref(false);
const primaryCropError = ref<string | null>(null);
const editingName = ref(false);
const nameInput = ref('');
const savingName = ref(false);
const renameError = ref<string | null>(null);
const nameInputEl = ref<HTMLInputElement | null>(null);

const nodeStatus = computed(() => {
  if (environment.value?.node_id == null) return null;
  return node.value?.status;
});

const currentCropLabel = computed(() => {
  if (!environment.value) return '';
  if (environment.value.primary_crop_id == null) return 'Unmanaged';
  const cropName =
    crops.value.find((crop) => crop.id === environment.value?.primary_crop_id)?.name ??
    `Crop ${environment.value.primary_crop_id}`;
  const stageName = schedule.activeSchedule.value?.stage_name ?? null;
  return stageName ? `${cropName} · ${stageName}` : cropName;
});

function openAssignment(): void {
  primaryCropError.value = null;
  assignmentOpen.value = true;
}

function closeAssignment(): void {
  assignmentOpen.value = false;
  primaryCropError.value = null;
}

async function applyPrimaryCrop(cropId: number | null): Promise<void> {
  if (!environment.value || assigningPrimaryCrop.value) return;

  assigningPrimaryCrop.value = true;
  primaryCropError.value = null;
  try {
    const { data, error: requestError } = await EnvironmentService.updateEnvironment({
      path: { id: environment.value.id },
      body: { primary_crop_id: cropId },
    });
    if (requestError) throw requestError;

    environment.value = data ?? {
      ...environment.value,
      primary_crop_id: cropId,
    };
    await schedule.refresh();
    assignmentOpen.value = false;
  } catch (err) {
    primaryCropError.value = apiErrorMessage(err, 'Unable to assign the primary crop.');
  } finally {
    assigningPrimaryCrop.value = false;
  }
}

function startRename(): void {
  if (!environment.value) return;
  nameInput.value = environment.value.name;
  renameError.value = null;
  editingName.value = true;
  void nextTick(() => {
    nameInputEl.value?.focus();
    nameInputEl.value?.select();
  });
}

function cancelRename(): void {
  editingName.value = false;
  renameError.value = null;
}

async function saveRename(): Promise<void> {
  if (!environment.value || savingName.value) return;
  const defaultName = node.value?.name || node.value?.hardware_uid || environment.value.name;
  const name = nameInput.value.trim() || defaultName;
  savingName.value = true;
  renameError.value = null;
  try {
    const { data, error: requestError } = await EnvironmentService.updateEnvironment({
      path: { id: environment.value.id },
      body: { name },
    });
    if (requestError) throw requestError;
    environment.value = data ?? { ...environment.value, name };
    editingName.value = false;
  } catch (err) {
    renameError.value = apiErrorMessage(err, 'Unable to rename the environment.');
  } finally {
    savingName.value = false;
  }
}

function widgetVisible(
  widgetId: string,
  stateFor: (id: string, defaultState: WidgetState) => WidgetState,
): boolean {
  return stateFor(widgetId, 'full') !== 'dismissed';
}

function showDensitySlider(
  stateFor: (id: string, defaultState: WidgetState) => WidgetState,
): boolean {
  return (
    widgetVisible(LIVE_TEMPERATURE_WIDGET_ID, stateFor) ||
    widgetVisible(LIVE_HUMIDITY_WIDGET_ID, stateFor)
  );
}
</script>

<template>
  <div class="mx-auto w-full max-w-5xl space-y-4 px-4 py-6">
    <div class="flex items-center justify-end">
      <DataRateBadge />
    </div>
    <div class="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
      <h1 class="flex min-w-0 flex-wrap items-center gap-x-2">
        <CanNodeIcon :status="nodeStatus" :last-seen-at="node?.last_seen_at" />
        <form
          v-if="editingName"
          class="flex min-w-0 items-center gap-1"
          @submit.prevent="saveRename"
        >
          <input
            ref="nameInputEl"
            v-model="nameInput"
            type="text"
            aria-label="Environment name"
            :disabled="savingName"
            class="min-w-0 rounded-md border border-gray-300 bg-white px-2 py-1 text-base font-semibold text-gray-900 focus:border-emerald-500 focus:outline-none disabled:opacity-60 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-100"
            @keydown.esc.prevent="cancelRename"
          />
          <button
            type="submit"
            class="btn btn-ghost btn-xs btn-square text-emerald-700 dark:text-emerald-400"
            title="Save name"
            aria-label="Save name"
            :disabled="savingName"
          >
            <CheckIcon class="size-4" />
          </button>
          <button
            type="button"
            class="btn btn-ghost btn-xs btn-square text-gray-600 dark:text-gray-300"
            title="Cancel rename"
            aria-label="Cancel rename"
            :disabled="savingName"
            @click="cancelRename"
          >
            <XMarkIcon class="size-4" />
          </button>
        </form>
        <template v-else>
          <span class="text-xl font-semibold">{{ environment?.name }}</span>
          <button
            v-if="environment"
            type="button"
            class="btn btn-ghost btn-xs btn-square text-gray-500 dark:text-gray-400"
            title="Rename environment"
            aria-label="Rename environment"
            @click="startRename"
          >
            <PencilIcon class="size-4" />
          </button>
        </template>
        <span v-if="environment?.descr" class="text-sm font-normal text-gray-500 dark:text-gray-400">
          — {{ environment.descr }}
        </span>
      </h1>
      <div class="flex items-center gap-2 text-sm text-gray-700 dark:text-gray-300">
        <span>{{ currentCropLabel }}</span>
        <button
          type="button"
          class="font-medium text-emerald-700 hover:underline dark:text-emerald-400"
          @click="openAssignment"
        >
          Change
        </button>
      </div>
    </div>
    <p v-if="renameError" class="text-sm text-red-700 dark:text-red-300">{{ renameError }}</p>
    <div v-if="loading">Loading...</div>
    <div v-else-if="error">{{ error }}</div>
    <template v-else>
      <p v-if="primaryCropError" class="text-sm text-red-700 dark:text-red-300">{{ primaryCropError }}</p>

      <WidgetBoard
        :widgets="ENVIRONMENT_WIDGETS"
        :scope-key="scopeKey"
        :reconcile-ready="!!environment"
      >
        <template #icon="{ widget }">
          <EnvironmentWidgetIcon :kind="widget.kind" />
        </template>
        <template #status="{ widget }">
          <EnvironmentSummaryStatus
            v-if="widget.kind === 'environment-summary'"
            :record="charts.latestReading.value"
          />
          <StageScheduleStatus
            v-else-if="widget.kind === 'stage-schedule'"
            :stage-name="schedule.activeSchedule.value?.stage_name ?? null"
          />
          <EnvironmentLiveValueStatus
            v-else-if="widget.kind === 'live-temperature'"
            label="Temp"
            :value="charts.latestReading.value?.temperature ?? null"
            unit="°C"
          />
          <EnvironmentLiveValueStatus
            v-else
            label="Humidity"
            :value="charts.latestReading.value?.humidity ?? null"
            unit="%"
          />
        </template>

        <template #default="{ widget }">
          <EnvironmentSummaryWidget
            v-if="widget.kind === 'environment-summary'"
            :record="charts.latestReading.value"
            :temperature-range="charts.temperatureRange.value"
            :humidity-range="charts.humidityRange.value"
          />
          <StageScheduleWidget
            v-else-if="widget.kind === 'stage-schedule'"
            :schedule="schedule.activeSchedule.value"
            :active-targets="schedule.activeTargets.value"
          />
          <EnvironmentLiveChartWidget
            v-else-if="widget.kind === 'live-temperature'"
            :chart-data="charts.temperatureChartData.value"
            :series="charts.temperatureChartSeries"
            :bands="charts.relayBands.value"
            :value-bands="charts.temperatureValueBands.value"
            :x-range="charts.xRange.value"
          />
          <EnvironmentLiveChartWidget
            v-else
            :chart-data="charts.humidityChartData.value"
            :series="charts.humidityChartSeries"
            :value-bands="charts.humidityValueBands.value"
            :x-range="charts.xRange.value"
          />
        </template>

        <template #footer="{ stateFor }">
          <ChartDensitySlider
            v-if="showDensitySlider(stateFor)"
            v-model="charts.plotDetail.value"
            :min="charts.bucketMin"
            :max="charts.bucketMax"
            :step="charts.bucketStep"
            :label="charts.bucketLabel.value"
          />
        </template>
      </WidgetBoard>
    </template>

    <PrimaryCropDialog
      :open="assignmentOpen"
      :crops="environmentCrops"
      :current-crop-id="environment?.primary_crop_id ?? null"
      :saving="assigningPrimaryCrop"
      :error="primaryCropError"
      @close="closeAssignment"
      @apply="applyPrimaryCrop"
    />
  </div>
</template>

<style scoped></style>
