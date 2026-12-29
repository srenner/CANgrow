<script setup lang="ts">
import { computed, nextTick, ref } from 'vue';
import { useRoute } from 'vue-router';
import { CheckIcon, PencilIcon, XMarkIcon } from '@heroicons/vue/24/outline';
import { Environment as EnvironmentService } from '@/api/sdk.gen';
import EnvironmentLiveSensorsStatus from '@/components/environment/widgets/EnvironmentLiveSensorsStatus.vue';
import EnvironmentLiveSensorsWidget from '@/components/environment/widgets/EnvironmentLiveSensorsWidget.vue';
import EnvironmentSummaryStatus from '@/components/environment/widgets/EnvironmentSummaryStatus.vue';
import EnvironmentSummaryWidget from '@/components/environment/widgets/EnvironmentSummaryWidget.vue';
import EnvironmentWidgetIcon from '@/components/environment/widgets/EnvironmentWidgetIcon.vue';
import StageScheduleStatus from '@/components/environment/widgets/StageScheduleStatus.vue';
import StageScheduleWidget from '@/components/environment/widgets/StageScheduleWidget.vue';
import { ENVIRONMENT_WIDGETS } from '@/components/environment/widgets/registry';
import NodeStatus from '@/components/nodes/widgets/NodeStatus.vue';
import NodeWidget from '@/components/nodes/widgets/NodeWidget.vue';
import PrimaryCropDialog from '@/components/PrimaryCropDialog.vue';
import EntityIcon from '@/components/ui/EntityIcon.vue';
import PageTitle from '@/components/ui/PageTitle.vue';
import DataRateBadge from '@/components/widgets/DataRateBadge.vue';
import WidgetBoard from '@/components/widgets/WidgetBoard.vue';
import { useDashboardLive, type DashboardTopic } from '@/composables/useDashboardLive';
import { useEnvironmentLiveCharts } from '@/composables/useEnvironmentLiveCharts';
import { useEnvironmentPage } from '@/composables/useEnvironmentPage';
import { useEnvironmentSchedule } from '@/composables/useEnvironmentSchedule';
import { apiErrorMessage } from '@/util/apiError';
import { canBusUnavailableMessage } from '@/util/canBus';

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
  reload,
} = useEnvironmentPage(id);

const schedule = useEnvironmentSchedule(id);
const charts = useEnvironmentLiveCharts(id, schedule.activeTargets);

const liveTopics = computed<DashboardTopic[]>(() =>
  node.value ? ['system-status', 'can-node-stats', 'can-frames'] : [],
);
const {
  canNodeStats,
  canFrames,
  systemStatus,
  errors: liveErrors,
} = useDashboardLive(liveTopics);
const canUnavailable = computed(() =>
  canBusUnavailableMessage(systemStatus.value, liveErrors.value['system-status'] ?? null),
);
const canStatsError = computed(() => liveErrors.value['can-node-stats'] ?? null);
const nodeStats = computed(() =>
  node.value ? (canNodeStats.value.get(node.value.id) ?? null) : null,
);
const nodeEnvironments = computed(() => (environment.value ? [environment.value] : []));

const assignmentOpen = ref(false);
const assigningPrimaryCrop = ref(false);
const primaryCropError = ref<string | null>(null);
const editingName = ref(false);
const nameInput = ref('');
const savingName = ref(false);
const renameError = ref<string | null>(null);
const nameInputEl = ref<HTMLInputElement | null>(null);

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

</script>

<template>
  <div class="mx-auto w-full max-w-5xl space-y-4 px-4 py-6">
    <PageTitle>
      <template #leading>
        <EntityIcon kind="environment" />
      </template>
      <template #default>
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
          <span>{{ environment?.name }}</span>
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
      </template>
      <template #meta>
        <span v-if="environment?.descr" class="text-sm font-normal text-gray-500 dark:text-gray-400">
          — {{ environment.descr }}
        </span>
      </template>
      <template #actions>
        <DataRateBadge />
      </template>
    </PageTitle>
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
          <EnvironmentLiveSensorsStatus
            v-else-if="widget.kind === 'live-sensors'"
            :temperature="charts.latestReading.value?.temperature ?? null"
            :humidity="charts.latestReading.value?.humidity ?? null"
          />
          <template v-else-if="widget.kind === 'node'">
            <NodeStatus
              v-if="node"
              :node="node"
              :stats="nodeStats"
              :stats-error="canStatsError"
              :can-unavailable="canUnavailable"
            />
            <span v-else class="text-xs text-gray-500 dark:text-gray-400">No node linked</span>
          </template>
        </template>

        <template #default="{ widget }">
          <EnvironmentSummaryWidget
            v-if="widget.kind === 'environment-summary'"
            :record="charts.latestReading.value"
            :crop-label="currentCropLabel"
            :temperature-range="charts.temperatureRange.value"
            :humidity-range="charts.humidityRange.value"
            @change-crop="openAssignment"
          />
          <StageScheduleWidget
            v-else-if="widget.kind === 'stage-schedule'"
            :schedule="schedule.activeSchedule.value"
            :active-targets="schedule.activeTargets.value"
          />
          <EnvironmentLiveSensorsWidget
            v-else-if="widget.kind === 'live-sensors'"
            :temperature-chart-data="charts.temperatureChartData.value"
            :temperature-series="charts.temperatureChartSeries"
            :temperature-bands="charts.relayBands.value"
            :temperature-value-bands="charts.temperatureValueBands.value"
            :humidity-chart-data="charts.humidityChartData.value"
            :humidity-series="charts.humidityChartSeries"
            :humidity-value-bands="charts.humidityValueBands.value"
            :x-range="charts.xRange.value"
          />
          <template v-else-if="widget.kind === 'node'">
            <NodeWidget
              v-if="node"
              :node="node"
              :linked-plant="null"
              :linked-environment="environment"
              plant-location="Unplaced"
              :environments="nodeEnvironments"
              :plant-sort-order="0"
              :environment-sort-order="1"
              :frames="canFrames"
              :stats="nodeStats"
              :stats-error="canStatsError"
              :can-unavailable="canUnavailable"
              @changed="reload"
            />
            <p v-else class="pt-3 text-sm text-gray-500 dark:text-gray-400">
              No node linked to this environment.
            </p>
          </template>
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
