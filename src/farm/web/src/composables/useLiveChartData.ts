import { computed, onBeforeUnmount, ref, shallowRef, toValue, watch, type ComputedRef, type MaybeRefOrGetter, type Ref, type ShallowRef, type WritableComputedRef } from 'vue';
import type { AlignedData } from 'uplot';

/** Minimum gap between chart rebuilds while the density slider moves. */
const REBUILD_THROTTLE_MS = 100;

export interface LiveChartDensity {
    /** Least detail (smallest bucket); the slider's left end. */
    min: number;
    /** Most detail (largest bucket); the slider's right end. */
    max: number;
    step: number;
    default: number;
}

export interface LiveChartDataOptions<T> {
    /** Ordered live records, oldest first. */
    records: MaybeRefOrGetter<T[]>;
    /** Canonical epoch-millisecond timestamp for a record. */
    getTime: (item: T) => number;
    /** Map records to uPlot's aligned `[x, ...series]` shape, in milliseconds. */
    toAlignedData: (records: T[]) => AlignedData;
    /** Reduce records for the chosen density; defaults to no reduction. */
    downsample?: (records: T[], bucketMs: number) => T[];
    /** Which bucket sizes the density slider offers. */
    density: LiveChartDensity;
    /** Called after each rebuild with the full record set, e.g. to rebuild bands. */
    onRebuild?: (records: T[]) => void;
}

export interface LiveChartData {
    bucketMs: Ref<number>;
    /** Inverted slider value: min = least detail, max = every sample. */
    plotDetail: WritableComputedRef<number>;
    bucketLabel: ComputedRef<string>;
    chartData: ShallowRef<AlignedData>;
    /** Full time extent of the live cache, independent of downsampling. */
    xRange: ComputedRef<[number, number] | null>;
    bucketMin: number;
    bucketMax: number;
    bucketStep: number;
}

function formatBucket(ms: number): string {
    if (ms <= 0) return 'All';
    return ms >= 1000 ? `${ms / 1000} s` : `${ms} ms`;
}

/**
 * Turns a live record cache into plot-ready chart data.
 *
 * Appearance concerns (axes, colors, rendering) belong to the chart component;
 * this owns the density setting, the throttled downsample, and the stable
 * x-axis extent shared by every live line graph.
 */
export function useLiveChartData<T>(options: LiveChartDataOptions<T>): LiveChartData {
    const { min, max, step, default: defaultBucketMs } = options.density;
    const bucketMs = ref(defaultBucketMs);

    const plotDetail = computed({
        // Slider runs min→max left→right: least detail on the left, every
        // sample on the right, so invert the bucket size.
        get: () => max - bucketMs.value,
        set: (value: number) => {
            bucketMs.value = max - value;
        },
    });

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

    const bucketLabel = computed(() => formatBucket(bucketMs.value));

    /**
     * Rebuild the plotted series. While `bucketMs > 0` only redraw when the
     * current bucket advances, so uPlot repaints at the chosen density instead
     * of on every firehose sample. `bucketMs === 0` redraws every message.
     */
    function rebuildChartData(force = false) {
        const records = toValue(options.records);

        if (bucketMs.value > 0 && !force) {
            const latest = records[records.length - 1];
            const bucket = latest ? Math.floor(options.getTime(latest) / bucketMs.value) : -1;
            if (bucket === lastRenderedBucket) return;
            lastRenderedBucket = bucket;
        }

        const series = options.downsample ? options.downsample(records, bucketMs.value) : records;
        chartData.value = options.toAlignedData(series);
        options.onRebuild?.(records);
    }

    /**
     * Coalesce rebuilds to at most one per `REBUILD_THROTTLE_MS`. Dragging the
     * density slider fires an input event per frame; without this each event
     * runs a full downsample plus a chart redraw. The trailing timer makes sure
     * the position the slider is released on is always rendered.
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
    watch(bucketMs, () => scheduleRebuild(true));

    onBeforeUnmount(() => {
        if (rebuildTimer !== undefined) window.clearTimeout(rebuildTimer);
    });

    return {
        bucketMs,
        plotDetail,
        bucketLabel,
        chartData,
        xRange,
        bucketMin: min,
        bucketMax: max,
        bucketStep: step,
    };
}
