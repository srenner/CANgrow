import type { EnvironmentHistoryPublic } from '@/api/types.gen';

export type FilterableField = 'temperature' | 'humidity' | 'gas';

/** `bucketMs <= 0` means "plot every sample"; otherwise one point per bucket. */
export const ALL_POINTS_BUCKET_MS = 0;
export const MIN_BUCKET_MS = 1000;
export const MAX_BUCKET_MS = 10000;
export const DEFAULT_BUCKET_MS = 0;

export interface FieldFilter {
    /** Absolute deviation always tolerated, so a steady window still rejects a lone spike. */
    floor: number;
    /** Number of recent accepted values used for the median/MAD baseline. */
    window: number;
}

/**
 * Per-field outlier tuning. Add a `gas` entry here (and to PLOTTED_FIELDS) to
 * gate gas readings later; no logic changes are needed.
 */
export const FIELD_FILTERS: Partial<Record<FilterableField, FieldFilter>> = {
    temperature: { floor: 0.1, window: 5 },
    humidity: { floor: 0.5, window: 5 },
};

/** Fields whose outliers drop the whole bucket's point. */
export const PLOTTED_FIELDS: FilterableField[] = ['temperature', 'humidity'];

function median(values: number[]): number {
    const sorted = [...values].sort((a, b) => a - b);
    const mid = sorted.length >> 1;
    return sorted.length % 2 === 0
        ? (sorted[mid - 1]! + sorted[mid]!) / 2
        : sorted[mid]!;
}

function isOutlier(value: number, window: number[], filter: FieldFilter): boolean {
    if (window.length < 3) return false;
    const centre = median(window);
    const tolerance = Math.max(3 * median(window.map((sample) => Math.abs(sample - centre))), filter.floor);
    return Math.abs(value - centre) > tolerance;
}

function isRowOutlier(record: EnvironmentHistoryPublic, windows: Record<FilterableField, number[]>): boolean {
    for (const field of PLOTTED_FIELDS) {
        const filter = FIELD_FILTERS[field];
        if (!filter) continue;

        const value = record[field];
        if (typeof value !== 'number' || !Number.isFinite(value)) continue;
        if (isOutlier(value, windows[field], filter)) return true;
    }
    return false;
}

/**
 * Reduce ordered records to the series the chart draws.
 *
 * `bucketMs <= 0` returns the input untouched. Otherwise outliers are removed
 * at the raw sample rate first, then the first surviving sample of each
 * `bucketMs` window is kept. Filtering before bucketing keeps the excluded
 * samples independent of the chosen density: bucketed points are far apart, so
 * real drift between them would otherwise look like a spike.
 *
 * Records must be sorted by `datetime`; `useLiveCache` maintains that order.
 */
export function downsampleSeries(
    records: EnvironmentHistoryPublic[],
    bucketMs: number,
): EnvironmentHistoryPublic[] {
    if (bucketMs <= 0) return records;

    const windows: Record<FilterableField, number[]> = {
        temperature: [],
        humidity: [],
        gas: [],
    };

    const clean: EnvironmentHistoryPublic[] = [];
    for (const record of records) {
        const outlier = isRowOutlier(record, windows);

        // Track every sample, accepted or not, so a sustained level change is
        // adopted after a few samples instead of being rejected indefinitely.
        for (const field of PLOTTED_FIELDS) {
            const filter = FIELD_FILTERS[field];
            const value = record[field];
            if (!filter || typeof value !== 'number' || !Number.isFinite(value)) continue;

            const window = windows[field];
            window.push(value);
            if (window.length > filter.window) window.shift();
        }

        if (!outlier) clean.push(record);
    }

    const result: EnvironmentHistoryPublic[] = [];
    let lastBucket = -1;
    for (const record of clean) {
        const bucket = Math.floor(record.datetime / bucketMs);
        if (bucket === lastBucket) continue;
        lastBucket = bucket;
        result.push(record);
    }

    return result;
}
