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
  PlantPublic,
} from '@/api/types.gen';
import {
  Crop as CropService,
  Environment as EnvironmentService,
  Node as NodeService,
  Plant as PlantService,
} from '@/api/sdk.gen';
import { apiErrorMessage } from '@/util/apiError';
import { recordJsonBytes } from '@/composables/useDataRate';

/** Loads a plant and the metadata needed by its page and widgets. */
export function usePlantPage(plantId: MaybeRefOrGetter<number | null>) {
  const plant = ref<PlantPublic | null>(null);
  const node = ref<NodePublic | null>(null);
  const crop = ref<CropPublic | null>(null);
  const environment = ref<EnvironmentPublic | null>(null);
  const loading = ref(false);
  const error = ref<string | null>(null);
  let requestToken = 0;

  const environmentId = computed(
    () => plant.value?.environment_id ?? crop.value?.environment_id ?? null,
  );

  async function load(): Promise<void> {
    const id = toValue(plantId);
    const token = ++requestToken;
    loading.value = true;
    error.value = null;
    node.value = null;
    crop.value = null;
    environment.value = null;

    try {
      if (id == null) {
        plant.value = null;
        return;
      }
      const plantResult = await PlantService.getPlant({ path: { id } });
      if (plantResult.error) throw plantResult.error;
      if (token !== requestToken) return;
      recordJsonBytes(plantResult.data ?? null);
      plant.value = plantResult.data ?? null;
      if (!plant.value) return;

      const [nodeResult, cropResult] = await Promise.all([
        plant.value.node_id != null
          ? NodeService.getNode({ path: { id: plant.value.node_id } })
          : Promise.resolve(null),
        plant.value.crop_id != null
          ? CropService.getCrop({ path: { id: plant.value.crop_id } })
          : Promise.resolve(null),
      ]);
      if (token !== requestToken) return;

      if (nodeResult && !nodeResult.error) {
        recordJsonBytes(nodeResult.data ?? null);
        node.value = nodeResult.data ?? null;
      }
      if (cropResult && !cropResult.error) {
        recordJsonBytes(cropResult.data ?? null);
        crop.value = cropResult.data ?? null;
      }

      const envId = environmentId.value;
      if (envId != null) {
        const envResult = await EnvironmentService.getEnvironment({
          path: { id: envId },
        });
        if (token !== requestToken) return;
        if (!envResult.error) {
          recordJsonBytes(envResult.data ?? null);
          environment.value = envResult.data ?? null;
        }
      }
    } catch (err) {
      if (token !== requestToken) return;
      error.value = apiErrorMessage(err, 'Unable to load the plant.');
    } finally {
      if (token === requestToken) loading.value = false;
    }
  }

  watch(
    () => toValue(plantId),
    () => {
      void load();
    },
    { immediate: true },
  );

  return {
    plant,
    node,
    crop,
    environment,
    environmentId,
    loading,
    error,
    reload: load,
  };
}
