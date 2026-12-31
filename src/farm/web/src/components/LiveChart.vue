<script lang="ts">
    export type LiveChartSeries = {
        label: string;
        /** Override the Y-axis label; defaults to the legend label. */
        axisLabel?: string;
        unit?: string;
        colorVar?: string;
        axis?: 'left' | 'right';
        /** Format legend and axis values; defaults to one decimal place. */
        formatValue?: (value: number) => string;
        /** Draw the series as a step line between samples. */
        stepped?: boolean;
    };

    export type LiveChartAxisRanges = Partial<
        Record<'left' | 'right', [number, number] | null>
    >;
</script>

<script setup lang="ts">
    import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';
    import uPlot, { type AlignedData } from 'uplot';
    import 'uplot/dist/uPlot.min.css';
    import { stripGutterPx, timeRegionsPlugin, type TimeRegion } from '@/components/charts/timeRegionsPlugin';
    import { valueBandsPlugin, type ValueBand } from '@/components/charts/valueBandsPlugin';
    import { useServerTime } from '@/composables/useServerTime';

    type ChartSeries = LiveChartSeries;

    const props = withDefaults(defineProps<{
        data: AlignedData;
        series: ChartSeries[];
        bands?: TimeRegion[];
        /** Horizontal shaded value ranges behind the series. */
        valueBands?: ValueBand[];
        /** Explicit Y-axis ranges keyed by side; data outside still expands the range. */
        axisRanges?: LiveChartAxisRanges;
        /** Full range of x axis; keeps the axis stable while downsampling. */
        xRange?: [number, number] | null;
        /** Maximum chart height in CSS pixels. */
        maxHeight?: number;
        /** Shorter, simplified chart for compact summary views. */
        compact?: boolean;
        /** Message shown while the chart has no data. */
        emptyMessage?: string;
        /** Accessible name for the chart canvas container. */
        ariaLabel?: string;
    }>(), {
        bands: () => [],
        valueBands: () => [],
        axisRanges: () => ({}),
        xRange: null,
        maxHeight: 320,
        compact: false,
        emptyMessage: 'Waiting for live data…',
        ariaLabel: undefined,
    });

    const DEFAULT_SERIES_COLORS = ['--chart-line', '--chart-line-2'];
    const hasRightAxis = computed(() => props.series.some((series) => series.axis === 'right'));

    function seriesLabel(series: ChartSeries): string {
        return series.unit ? `${series.label} (${series.unit})` : series.label;
    }

    function seriesStroke(series: ChartSeries, index: number): string {
        return cssVar(series.colorVar ?? DEFAULT_SERIES_COLORS[index] ?? '--chart-line', '#dc2626');
    }

    function axisLabel(axis: 'left' | 'right'): string {
        const series = props.series.find((item) => (item.axis ?? 'left') === axis);
        if (!series) return '';
        if (!series.axisLabel) return seriesLabel(series);
        return series.unit ? `${series.axisLabel} (${series.unit})` : series.axisLabel;
    }

    function formatValue(series: ChartSeries | undefined, value: number): string {
        return series?.formatValue ? series.formatValue(value) : value.toFixed(1);
    }

    function formatAxisValue(axis: 'left' | 'right', value: number): string {
        const series = props.series.find((item) => (item.axis ?? 'left') === axis);
        return formatValue(series, value);
    }

    const chart = ref<HTMLDivElement | null>(null);
    const isEmpty = computed(() => (props.data[0]?.length ?? 0) === 0);

    /** Room above the plot reserved for stacked strip regions (relay rows). */
    const topGutter = computed(() => stripGutterPx(props.bands));
    /** Breathing room above any strips. */
    const CHART_TOP_PAD = 8;

    const regionsPlugin = timeRegionsPlugin();
    const valueBandsRenderer = valueBandsPlugin();
    const { formatTime, timezone, utcOffsetMinutes } = useServerTime();

    let plot: uPlot | null = null;
    let resizeObserver: ResizeObserver | null = null;
    let themeObserver: MutationObserver | null = null;
    let lastWidth = 0;

    /** Show seconds only while the visible range is short; otherwise minutes are enough. */
    const SECONDS_TICK_MAX_SPAN = 2 * 60;

    /** Convert the canonical millisecond x-axis to the seconds uPlot expects. */
    function toChartData(data: AlignedData): AlignedData {
        const [x, ...series] = data;
        return [Array.from(x, (t) => t / 1000), ...series] as AlignedData;
    }

    function cssVar(name: string, fallback: string): string {
        if (!chart.value) return fallback;
        return getComputedStyle(chart.value).getPropertyValue(name).trim() || fallback;
    }

    function chartSize(width = chart.value?.clientWidth ?? 0) {
        const safeWidth = Math.max(props.compact ? 160 : 200, Math.floor(width || 320));
        if (props.compact) {
            return {
                width: safeWidth,
                height: Math.round(Math.max(60, Math.min(props.maxHeight, 120))),
            };
        }
        return {
            width: safeWidth,
            height: Math.round(Math.max(200, Math.min(props.maxHeight, safeWidth * 0.5))),
        };
    }

    function buildOptions(): uPlot.Options {
        const compact = props.compact;
        const axisColor = cssVar('--chart-axis', '#475569');
        const gridColor = cssVar('--chart-grid', 'rgba(100, 116, 139, 0.18)');
        const axisFont = `${compact ? 9 : 11}px system-ui, -apple-system, "Segoe UI", Roboto, sans-serif`;
        const labelFont = `600 ${axisFont}`;

        function axisRange(axis: 'left' | 'right'): uPlot.Scale.Range {
            return (_u, min, max, scaleKey) => {
                let lo = Number.isFinite(min) ? min : Infinity;
                let hi = Number.isFinite(max) ? max : -Infinity;

                const explicit = props.axisRanges[axis];
                if (explicit) {
                    lo = Number.isFinite(lo) ? Math.min(explicit[0], lo) : explicit[0];
                    hi = Number.isFinite(hi) ? Math.max(explicit[1], hi) : explicit[1];
                }

                for (const band of props.valueBands) {
                    if ((band.scale ?? 'y') !== scaleKey) continue;
                    const extend = band.padding ?? 0;
                    lo = Math.min(lo, band.min - extend);
                    hi = Math.max(hi, band.max + extend);
                }
                if (!Number.isFinite(lo) || !Number.isFinite(hi)) return [0, 1];
                if (lo === hi) return [lo - 1, hi + 1];
                if (explicit) return [lo, hi];
                const pad = Math.max((hi - lo) * 0.1, 0.5);
                return [lo - pad, hi + pad];
            };
        }

        const axisBase = {
            stroke: axisColor,
            font: axisFont,
            ticks: { stroke: axisColor, width: 1, size: 4 },
            border: { stroke: axisColor, width: 1 },
            labelFont,
            labelSize: compact ? 0 : 16,
            labelGap: compact ? 0 : 4,
        };

        const axes: uPlot.Axis[] = [
            {
                ...axisBase,
                grid: { show: !compact, stroke: gridColor, width: 1 },
                label: compact ? '' : 'Time',
                size: compact ? 18 : 30,
                gap: compact ? 2 : 4,
                space: compact ? 120 : 80,
                values: (u, splits) => {
                    const span = Math.abs((u.scales.x?.max ?? 0) - (u.scales.x?.min ?? 0));
                    return splits.map((v) => formatTime(v * 1000, span <= SECONDS_TICK_MAX_SPAN));
                },
            },
            {
                ...axisBase,
                grid: { stroke: gridColor, width: 1 },
                scale: 'y',
                label: compact ? '' : axisLabel('left'),
                size: compact ? 28 : 44,
                gap: compact ? 2 : 4,
                space: compact ? 24 : 30,
                values: (_u, splits) => splits.map((v) => formatAxisValue('left', v)),
            },
        ];

        if (hasRightAxis.value) {
            axes.push({
                ...axisBase,
                grid: { show: false },
                scale: 'y2',
                side: 1,
                label: compact ? '' : axisLabel('right'),
                size: compact ? 28 : 44,
                gap: compact ? 2 : 4,
                space: compact ? 24 : 30,
                values: (_u, splits) => splits.map((v) => formatAxisValue('right', v)),
            });
        }

        const xScaleRange: uPlot.Scale.Range = (_u, min, max) => {
            const range = props.xRange;
            return range ? [range[0] / 1000, range[1] / 1000] : [min, max];
        };

        return {
            ...chartSize(),
            padding: [compact ? 4 : CHART_TOP_PAD + topGutter.value, compact ? 6 : 8, 0, compact ? 2 : 4],
            plugins: [regionsPlugin, valueBandsRenderer],
            legend: { show: true, live: true },
            cursor: {
                show: true,
                y: false,
                points: { size: 6 },
                drag: { setScale: false, x: false, y: false },
            },
            scales: {
                x: { time: true, range: xScaleRange },
                y: { auto: true, range: axisRange('left') },
                ...(hasRightAxis.value ? { y2: { auto: true, range: axisRange('right') } } : {}),
            },
            axes,
            series: [
                {},
                ...props.series.map((series, index) => ({
                    label: seriesLabel(series),
                    stroke: seriesStroke(series, index),
                    scale: series.axis === 'right' ? 'y2' : 'y',
                    width: compact ? 1.5 : 2,
                    points: { show: false },
                    paths: series.stepped ? uPlot.paths.stepped?.({ align: 1 }) : undefined,
                    value: (_u: uPlot, v: number | null) => (
                        typeof v === 'number' && Number.isFinite(v) ? formatValue(series, v) : '—'
                    ),
                })),
            ],
        };
    }

    function createPlot() {
        if (!chart.value) return;

        plot?.destroy();
        regionsPlugin.setRegions(props.bands);
        valueBandsRenderer.setBands(props.valueBands);
        plot = new uPlot(buildOptions(), toChartData(props.data), chart.value);
        lastWidth = chart.value.clientWidth;
    }

    function resizePlot() {
        if (!plot || !chart.value) return;

        const width = chart.value.clientWidth;
        if (width <= 0 || width === lastWidth) return;

        lastWidth = width;
        plot.setSize(chartSize(width));
    }

    // ### LIFECYCLE #######

    onMounted(() => {
        createPlot();

        if (chart.value) {
            resizeObserver = new ResizeObserver(resizePlot);
            resizeObserver.observe(chart.value);
        }

        themeObserver = new MutationObserver(createPlot);
        themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
    });

    onBeforeUnmount(() => {
        resizeObserver?.disconnect();
        themeObserver?.disconnect();
        plot?.destroy();

        resizeObserver = null;
        themeObserver = null;
        plot = null;
    });

    // ### END LIFECYCLE ###

    // ### WATCHERS #######

    watch(() => props.data, (data) => {
        plot?.setData(toChartData(data));
    });

    watch(() => props.xRange, (range) => {
        if (!plot || !range) return;
        plot.setScale('x', { min: range[0] / 1000, max: range[1] / 1000 });
    });

    watch(() => props.bands, (bands) => {
        regionsPlugin.setRegions(bands);
    });

    watch(() => props.valueBands, () => {
        if (chart.value) createPlot();
    });

    // Padding is fixed at construction, so reserve the strip gutter by
    // rebuilding the plot when its height changes.
    watch(topGutter, () => {
        if (chart.value) createPlot();
    });

    watch(() => props.series, () => {
        if (chart.value) createPlot();
    });

    watch([timezone, utcOffsetMinutes], () => {
        if (chart.value) createPlot();
    });

    // ### END WATCHERS ###

</script>

<template>
    <div
        :class="[
            'w-full border border-gray-200 bg-white dark:border-gray-800 dark:bg-black',
            compact ? 'rounded-md p-1.5' : 'rounded-lg p-2 shadow-sm sm:p-3',
        ]"
    >
        <div class="relative w-full">
            <div
                ref="chart"
                :class="['live-chart w-full', { 'is-compact': compact }]"
                role="img"
                :aria-label="ariaLabel ?? `Live ${series.map((item) => item.label).join(', ')} chart`"
            ></div>
            <div
                v-if="isEmpty"
                :class="[
                    'pointer-events-none absolute inset-0 flex items-center justify-center text-gray-500 dark:text-gray-400',
                    compact ? 'text-[10px]' : 'text-xs',
                ]"
            >
                {{ emptyMessage }}
            </div>
        </div>
    </div>
</template>

<style scoped>
.live-chart :deep(.u-legend) {
    margin: 0 0 4px;
    color: var(--chart-text);
    font-size: 12px;
    text-align: left;
}

.live-chart.is-compact :deep(.u-legend) {
    margin: 0 0 2px;
    font-size: 10px;
}

.live-chart :deep(.u-legend .u-marker) {
    width: 0.6em;
    height: 0.6em;
}

.live-chart :deep(.u-cursor-x),
.live-chart :deep(.u-cursor-y) {
    border-color: var(--chart-axis) !important;
}

.live-chart :deep(.u-select) {
    background: var(--chart-fill);
}
</style>
