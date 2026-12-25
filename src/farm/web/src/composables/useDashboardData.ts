import { computed, onMounted, ref } from 'vue';
import type { CropPublic, EnvironmentPublic, NodePublic, PlantPublic } from '@/api/types.gen';
import {
  Crop as CropService,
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
  const plants = ref<PlantPublic[]>([]);
  const environmentError = ref<string | null>(null);
  const actionBusy = ref(false);
  const actionError = ref<string | null>(null);

  const {
    snapshots,
    nodes,
    error: liveError,
    refresh: refreshLive,
  } = useEnvironmentSnapshots();

  const environmentContents = computed(() =>
    buildEnvironmentContents(environments.value, crops.value, plants.value),
  );

  function hasContents(env: EnvironmentPublic): boolean {
    const contents = environmentContents.value.get(env.id);
    return contents !== undefined && (contents.crops.length > 0 || contents.plants.length > 0);
  }

  const activeEnvironments = computed(() =>
    environments.value.filter((env) => env.is_active && hasContents(env)),
  );

  async function loadData(): Promise<void> {
    environmentError.value = null;
    try {
      const [environmentsResult, cropsResult, plantsResult] = await Promise.all([
        EnvironmentService.listEnvironments(),
        CropService.listCrops(),
        PlantService.listPlants(),
      ]);
      if (environmentsResult.error) throw environmentsResult.error;
      if (cropsResult.error) throw cropsResult.error;
      if (plantsResult.error) throw plantsResult.error;
      environments.value = environmentsResult.data ?? [];
      crops.value = cropsResult.data ?? [];
      plants.value = plantsResult.data ?? [];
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

  onMounted(() => {
    void loadData();
  });

  return {
    environments,
    crops,
    plants,
    snapshots,
    nodes,
    environmentContents,
    activeEnvironments,
    environmentError,
    liveError,
    actionBusy,
    actionError,
    placePlant,
    createEnvironment,
  };
}
