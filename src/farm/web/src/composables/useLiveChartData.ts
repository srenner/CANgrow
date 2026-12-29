import { computed, onBeforeUnmount, shallowRef, toValue, watch, type ComputedRef, type MaybeRefOrGetter, type ShallowRef } from 'vue';
import type { AlignedData } from 'uplot';

/** Minimum gap between chart rebuilds while the feed rate changes. */
const REBUILD_THROTTLE_MS = 100;

export interface LiveChartDataOptions<T> {
    /** Ordered live records, oldest first. */
    records: MaybeRefOrGetter<T[]>;
    /** Canonical epoch-millisecond timestamp for a record. */
    getTime: (item: T) => number;
    /** Map records to uPlot's aligned `[x, ...series]` shape, in milliseconds. */
    toAlignedData: (records: T[]) => AlignedData;
    /** Reduce records for the chosen feed rate; defaults to no reduction. */
    downsample?: (records: T[], bucketMs: number) => T[];
    /** Time represented by one plotted point, in milliseconds; 0 plots every sample. */
    bucketMs: MaybeRefOrGetter<number>;
    /** Called after each rebuild with the full record set, e.g. to rebuild bands. */
    onRebuild?: (records: T[]) => void;
}

export interface LiveChartData {
    chartData: ShallowRef<AlignedData>;
    /** Full time extent of the live cache, independent of downsampling. */
    xRange: ComputedRef<[number, number] | null>;
}

/**
 * Turns a live record cache into plot-ready chart data.
 *
 * Appearance concerns (axes, colors, rendering) belong to the chart component;
 * this owns the throttled downsample and the stable x-axis extent shared by
 * every live line graph.
 */
export function useLiveChartData<T>(options: LiveChartDataOptions<T>): LiveChartData {
    // Seed with an empty aligned dataset so the column count matches the
    // caller's series list before the first (throttled) rebuild runs.
    const chartData = shallowRef<AlignedData>(options.toAlignedData([]));
    let lastRenderedBucket = -1;
    let rebuildTimer: number | undefined;
    let pendingForce = false;

    const xRange = computed<[number, number] | null>(() => {
        const records = toValue(options.records);
        if (records.length === 0) return null;
        return [options.getTime(records[0]!), options.getTime(records[records.length - 1]!)];
    });

    /**
     * Rebuild the plotted series. While `bucketMs > 0` only redraw when the
     * current bucket advances, so uPlot repaints at the chosen rate instead
     * of on every firehose sample. `bucketMs === 0` redraws every message.
     */
    function rebuildChartData(force = false) {
        const records = toValue(options.records);
        const bucketMs = toValue(options.bucketMs);

        if (bucketMs > 0 && !force) {
            const latest = records[records.length - 1];
            const bucket = latest ? Math.floor(options.getTime(latest) / bucketMs) : -1;
            if (bucket === lastRenderedBucket) return;
            lastRenderedBucket = bucket;
        }

        const series = options.downsample ? options.downsample(records, bucketMs) : records;
        chartData.value = options.toAlignedData(series);
        options.onRebuild?.(records);
    }

    /**
     * Coalesce rebuilds to at most one per `REBUILD_THROTTLE_MS`. Dragging the
     * rate slider fires an input event per frame; without this each event runs
     * a full downsample plus a chart redraw. The trailing timer makes sure the
     * position the slider is released on is always rendered.
     */
    function scheduleRebuild(force = false) {
        pendingForce = pendingForce || force;
        if (rebuildTimer !== undefined) return;

        rebuildTimer = window.setTimeout(() => {
            rebuildTimer = undefined;
            const nextForce = pendingForce;
            pendingForce = false;
            if (nextForce) lastRenderedBucket = -1;
            rebuildChartData(nextForce);
        }, REBUILD_THROTTLE_MS);
    }

    watch(() => toValue(options.records), () => scheduleRebuild(), { immediate: true });
    watch(() => toValue(options.bucketMs), () => scheduleRebuild(true));

    onBeforeUnmount(() => {
        if (rebuildTimer !== undefined) window.clearTimeout(rebuildTimer);
    });

    return {
        chartData,
        xRange,
    };
}
