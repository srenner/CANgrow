import { computed, onBeforeUnmount, ref, toValue, watch, type MaybeRefOrGetter } from 'vue';
import type { CropStageHistoryPublic } from '@/api/types.gen';
import { Crop as CropService } from '@/api/sdk.gen';
import { apiErrorMessage } from '@/util/apiError';

/**
 * Loads stage history for the given crops and exposes each crop's current
 * stage name. Refetches when the crop ID set changes and ignores stale results.
 */
export function useCropCurrentStages(cropIds: MaybeRefOrGetter<number[]>) {
  const histories = ref<Record<number, CropStageHistoryPublic[]>>({});
  const loading = ref(false);
  const loaded = ref(false);
  const error = ref<string | null>(null);
  let requestSequence = 0;

  async function load(ids: number[]): Promise<void> {
    const sequence = ++requestSequence;
    loading.value = true;
    error.value = null;
    const entries = await Promise.all(
      ids.map(async (id): Promise<{
        id: number;
        history: CropStageHistoryPublic[] | null;
        error?: string;
      }> => {
        try {
          const result = await CropService.listCropStageHistory({ path: { id } });
          if (result.error) throw result.error;
          return { id, history: result.data ?? [] };
        } catch (err) {
          return {
            id,
            history: null,
            error: apiErrorMessage(err, 'Unable to load crop stages.'),
          };
        }
      }),
    );
    if (sequence !== requestSequence) return;
    let firstError: string | null = null;
    const next: Record<number, CropStageHistoryPublic[]> = {};
    for (const entry of entries) {
      if (entry.history === null) {
        firstError ??= entry.error ?? 'Unable to load crop stages.';
      } else {
        next[entry.id] = entry.history;
      }
    }
    histories.value = next;
    error.value = firstError;
    loaded.value = true;
    loading.value = false;
  }

  watch(
    () => [...new Set(toValue(cropIds))].sort((a, b) => a - b).join(','),
    (key) => {
      const ids = key
        .split(',')
        .map((value) => Number(value))
        .filter((value) => Number.isFinite(value));
      void load(ids);
    },
    { immediate: true },
  );

  onBeforeUnmount(() => {
    requestSequence += 1;
  });

  const currentStageByCrop = computed(() => {
    const result = new Map<number, string>();
    for (const [cropId, history] of Object.entries(histories.value)) {
      const current = [...history].reverse().find((entry) => entry.left_at == null);
      if (!current) continue;
      result.set(Number(cropId), current.stage_name ?? `Stage ${current.stage_id}`);
    }
    return result;
  });

  return { currentStageByCrop, loading, loaded, error };
}
