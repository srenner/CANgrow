import { computed, ref } from 'vue';
import {
    ALL_POINTS_BUCKET_MS,
    MAX_BUCKET_MS,
    MIN_BUCKET_MS,
} from '@/util/downsample';

/**
 * Slider value: higher is faster, max plots every sample. The chart feed
 * consumes the equivalent bucket size, where 0 means every sample.
 */
const feedRate = ref(MAX_BUCKET_MS);

export function formatFeedRate(ms: number): string {
    if (ms <= ALL_POINTS_BUCKET_MS) return 'All';
    return ms >= 1000 ? `${ms / 1000} s` : `${ms} ms`;
}

/** Restore the session feed rate to full detail. */
export function resetFeedRate(): void {
    feedRate.value = MAX_BUCKET_MS;
}

/** Shared in-memory chart feed rate; survives navigation, resets on reload. */
export function useFeedRate() {
    const bucketMs = computed(() => MAX_BUCKET_MS - feedRate.value);
    return {
        feedRate,
        bucketMs,
        label: computed(() => formatFeedRate(bucketMs.value)),
        min: ALL_POINTS_BUCKET_MS,
        max: MAX_BUCKET_MS,
        step: MIN_BUCKET_MS,
    };
}
