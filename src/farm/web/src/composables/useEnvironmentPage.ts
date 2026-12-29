import {
  computed,
  ref,
  toValue,
  watch,
  type MaybeRefOrGetter,
} from 'vue';
import type {
  CropPublic,
  EnvironmentPublic,
  NodePublic,
} from '@/api/types.gen';
import {
  Crop as CropService,
  Environment as EnvironmentService,
  Node as NodeService,
} from '@/api/sdk.gen';
import { recordJsonBytes } from '@/composables/useDataRate';
import { apiErrorMessage } from '@/util/apiError';
import { useDashboardLive } from '@/composables/useDashboardLive';

/** Loads an environment, its node, and the crop list used for assignments. */
export function useEnvironmentPage(environmentId: MaybeRefOrGetter<number | null>) {
  const environment = ref<EnvironmentPublic | null>(null);
  const node = ref<NodePublic | null>(null);
  const crops = ref<CropPublic[]>([]);
  const loading = ref(false);
  const error = ref<string | null>(null);
  let requestToken = 0;
  const { nodes: liveNodes } = useDashboardLive(['nodes']);

  function syncLiveNode(): void {
    const current = node.value;
    if (!current) return;
    const live = liveNodes.value?.find((item) => item.id === current.id);
    if (live) node.value = live;
  }

  const environmentCrops = computed(() =>
    crops.value.filter((crop) => crop.environment_id === environment.value?.id),
  );

  async function load(): Promise<void> {
    const id = toValue(environmentId);
    const token = ++requestToken;
    loading.value = true;
    error.value = null;
    node.value = null;

    try {
      if (id == null) {
        environment.value = null;
        crops.value = [];
        return;
      }
      const envResult = await EnvironmentService.getEnvironment({ path: { id } });
      if (envResult.error) throw envResult.error;
      if (token !== requestToken) return;
      recordJsonBytes(envResult.data ?? null);
      environment.value = envResult.data ?? null;
      if (!environment.value) return;

      const nodeId = environment.value.node_id;
      const [nodeResult, cropsResult] = await Promise.all([
        nodeId != null
          ? NodeService.getNode({ path: { id: nodeId } })
          : Promise.resolve(null),
        CropService.listCrops(),
      ]);
      if (token !== requestToken) return;

      if (nodeResult && !nodeResult.error) {
        recordJsonBytes(nodeResult.data ?? null);
        node.value = nodeResult.data ?? null;
        syncLiveNode();
      }
      if (!cropsResult.error) {
        recordJsonBytes(cropsResult.data ?? []);
        crops.value = cropsResult.data ?? [];
      }
    } catch (err) {
      if (token !== requestToken) return;
      error.value = apiErrorMessage(err, `Error loading environment ${id ?? ''}`.trim());
    } finally {
      if (token === requestToken) loading.value = false;
    }
  }

  watch(
    () => toValue(environmentId),
    () => {
      void load();
    },
    { immediate: true },
  );

  watch(liveNodes, syncLiveNode);

  return {
    environment,
    node,
    crops,
    environmentCrops,
    loading,
    error,
    reload: load,
  };
}
