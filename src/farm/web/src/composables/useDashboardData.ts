import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import type {
  CropPublic,
  CropStageHistoryPublic,
  CropTypePublic,
  EnvironmentPublic,
  EnvironmentStageSchedulePublic,
  NodePublic,
  PlantPublic,
} from '@/api/types.gen';
import {
  Crop as CropService,
  CropType as CropTypeService,
  Environment as EnvironmentService,
  Node as NodeService,
  Plant as PlantService,
} from '@/api/sdk.gen';
import { useEnvironmentSnapshots } from '@/composables/useEnvironmentSnapshots';
import { apiErrorMessage } from '@/util/apiError';
import { buildEnvironmentContents } from '@/util/environmentContents';

/**
 * Dashboard data layer: loads environment/crop/plant records once and shares
 * the polled snapshots and node registry across all dashboard widgets.
 */
export function useDashboardData() {
  const environments = ref<EnvironmentPublic[]>([]);
  const crops = ref<CropPublic[]>([]);
  const cropTypes = ref<CropTypePublic[]>([]);
  const cropStageHistories = ref<Record<number, CropStageHistoryPublic[]>>({});
  const environmentSchedules = ref<Map<number, EnvironmentStageSchedulePublic | null>>(new Map());
  const plants = ref<PlantPublic[]>([]);
  const environmentError = ref<string | null>(null);
  const actionBusy = ref(false);
  const actionError = ref<string | null>(null);
  const dataLoaded = ref(false);

  const {
    snapshots,
    nodes,
    error: liveError,
    refresh: refreshLive,
  } = useEnvironmentSnapshots();

  const environmentContents = computed(() =>
    buildEnvironmentContents(environments.value, crops.value, plants.value),
  );

  function hasGrowingPlants(env: EnvironmentPublic): boolean {
    const contents = environmentContents.value.get(env.id);
    return contents !== undefined && contents.plants.length > 0;
  }

  const activeEnvironments = computed(() =>
    environments.value.filter((env) => env.is_active && hasGrowingPlants(env)),
  );

  async function loadCropStageHistories(): Promise<void> {
    const entries = await Promise.all(
      crops.value.map(async (crop) => {
        const result = await CropService.listCropStageHistory({ path: { id: crop.id } });
        return [crop.id, result.error ? [] : result.data ?? []] as const;
      }),
    );
    cropStageHistories.value = Object.fromEntries(entries);
  }

  async function loadEnvironmentSchedules(): Promise<void> {
    const entries = await Promise.all(
      environments.value.map(async (environment) => {
        if (environment.primary_crop_id == null) return [environment.id, null] as const;
        const result = await EnvironmentService.getEnvironmentActiveSchedule({
          path: { id: environment.id },
        });
        return [environment.id, result.error ? null : result.data ?? null] as const;
      }),
    );
    environmentSchedules.value = new Map(entries);
  }

  async function loadData(): Promise<void> {
    environmentError.value = null;
    try {
      const [environmentsResult, cropsResult, cropTypesResult, plantsResult] = await Promise.all([
        EnvironmentService.listEnvironments(),
        CropService.listCrops(),
        CropTypeService.listCropTypes(),
        PlantService.listPlants(),
      ]);
      if (environmentsResult.error) throw environmentsResult.error;
      if (cropsResult.error) throw cropsResult.error;
      if (cropTypesResult.error) throw cropTypesResult.error;
      if (plantsResult.error) throw plantsResult.error;
      environments.value = environmentsResult.data ?? [];
      crops.value = cropsResult.data ?? [];
      cropTypes.value = cropTypesResult.data ?? [];
      plants.value = plantsResult.data ?? [];
      await Promise.all([loadCropStageHistories(), loadEnvironmentSchedules()]);
      dataLoaded.value = true;
    } catch (err) {
      environmentError.value = apiErrorMessage(err, 'Unable to load environments.');
    }
  }

  function nextSortOrder(items: { sort_order: number }[]): number {
    return items.reduce((max, item) => Math.max(max, item.sort_order), -1) + 1;
  }

  async function markNodeAssigned(node: NodePublic): Promise<void> {
    if (node.status !== 'discovered') return;
    const result = await NodeService.updateNode({
      path: { id: node.id },
      body: { status: 'assigned' },
    });
    if (result.error) throw result.error;
  }

  async function placePlant(node: NodePublic, environmentId: number): Promise<void> {
    actionBusy.value = true;
    actionError.value = null;
    try {
      const result = await PlantService.createPlant({
        body: {
          node_id: node.id,
          name: node.name || node.hardware_uid,
          species: '',
          environment_id: environmentId,
          crop_id: null,
          auto_watering: true,
          sort_order: nextSortOrder(plants.value),
        },
      });
      if (result.error) throw result.error;
      await markNodeAssigned(node);
      await Promise.all([loadData(), refreshLive()]);
    } catch (err) {
      actionError.value = apiErrorMessage(err, 'Unable to place the plant node.');
    } finally {
      actionBusy.value = false;
    }
  }

  async function createEnvironment(node: NodePublic): Promise<void> {
    actionBusy.value = true;
    actionError.value = null;
    try {
      const result = await EnvironmentService.createEnvironment({
        body: {
          node_id: node.id,
          name: node.name || node.hardware_uid,
          descr: '',
          sort_order: nextSortOrder(environments.value),
        },
      });
      if (result.error) throw result.error;
      await markNodeAssigned(node);
      await Promise.all([loadData(), refreshLive()]);
    } catch (err) {
      actionError.value = apiErrorMessage(err, 'Unable to create the environment.');
    } finally {
      actionBusy.value = false;
    }
  }

  let scheduleTimer: number | undefined;

  onMounted(() => {
    void loadData();
    scheduleTimer = window.setInterval(() => {
      void loadEnvironmentSchedules();
    }, 60_000);
  });

  onBeforeUnmount(() => {
    if (scheduleTimer !== undefined) window.clearInterval(scheduleTimer);
  });

  return {
    environments,
    crops,
    cropTypes,
    cropStageHistories,
    environmentSchedules,
    plants,
    snapshots,
    nodes,
    environmentContents,
    activeEnvironments,
    environmentError,
    liveError,
    actionBusy,
    actionError,
    dataLoaded,
    placePlant,
    createEnvironment,
  };
}
