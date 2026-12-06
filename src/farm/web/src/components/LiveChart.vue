<script setup lang="ts">
    import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';
    import uPlot, { type AlignedData } from 'uplot';
    import 'uplot/dist/uPlot.min.css';
    import { timeRegionsPlugin, type TimeRegion } from '@/components/charts/timeRegionsPlugin';

    const props = withDefaults(defineProps<{
        data: AlignedData;
        label?: string;
        unit?: string;
        bands?: TimeRegion[];
    }>(), {
        label: 'Temperature',
        unit: '°C',
        bands: () => [],
    });

    const chart = ref<HTMLDivElement | null>(null);
    const isEmpty = computed(() => (props.data[0]?.length ?? 0) === 0);

    const regionsPlugin = timeRegionsPlugin();

    let plot: uPlot | null = null;
    let resizeObserver: ResizeObserver | null = null;
    let themeObserver: MutationObserver | null = null;
    let lastWidth = 0;

    const timeWithSeconds = new Intl.DateTimeFormat(undefined, {
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
    });
    const timeWithMinutes = new Intl.DateTimeFormat(undefined, {
        hour: '2-digit',
        minute: '2-digit',
    });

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
        const safeWidth = Math.max(200, Math.floor(width || 320));
        return {
            width: safeWidth,
            height: Math.round(Math.max(200, Math.min(320, safeWidth * 0.5))),
        };
    }

    function buildOptions(): uPlot.Options {
        const axisColor = cssVar('--chart-axis', '#475569');
        const gridColor = cssVar('--chart-grid', 'rgba(100, 116, 139, 0.18)');
        const lineColor = cssVar('--chart-line', '#dc2626');
        const axisFont = '11px system-ui, -apple-system, "Segoe UI", Roboto, sans-serif';
        const labelFont = `600 ${axisFont}`;
        const seriesLabel = props.unit ? `${props.label} (${props.unit})` : props.label;

        return {
            ...chartSize(),
            padding: [8, 8, 0, 4],
            plugins: [regionsPlugin],
            legend: { show: true, live: true },
            cursor: {
                show: true,
                y: false,
                points: { size: 6 },
                drag: { setScale: false, x: false, y: false },
            },
            scales: {
                x: { time: true },
                y: {
                    auto: true,
                    range: (_u, min, max) => {
                        if (!Number.isFinite(min) || !Number.isFinite(max)) return [0, 1];
                        if (min === max) return [min - 1, max + 1];
                        const pad = Math.max((max - min) * 0.1, 0.5);
                        return [min - pad, max + pad];
                    },
                },
            },
            axes: [
                {
                    stroke: axisColor,
                    font: axisFont,
                    grid: { stroke: gridColor, width: 1 },
                    ticks: { stroke: axisColor, width: 1, size: 4 },
                    border: { stroke: axisColor, width: 1 },
                    label: 'Time',
                    labelFont,
                    labelSize: 16,
                    labelGap: 4,
                    size: 30,
                    gap: 4,
                    space: 80,
                    values: (u, splits) => {
                        const span = Math.abs((u.scales.x?.max ?? 0) - (u.scales.x?.min ?? 0));
                        const formatter = span <= SECONDS_TICK_MAX_SPAN ? timeWithSeconds : timeWithMinutes;
                        return splits.map((v) => formatter.format(v * 1000));
                    },
                },
                {
                    stroke: axisColor,
                    font: axisFont,
                    grid: { stroke: gridColor, width: 1 },
                    ticks: { stroke: axisColor, width: 1, size: 4 },
                    border: { stroke: axisColor, width: 1 },
                    label: seriesLabel,
                    labelFont,
                    labelSize: 16,
                    labelGap: 4,
                    size: 44,
                    gap: 4,
                    space: 30,
                    values: (_u, splits) => splits.map((v) => v.toFixed(1)),
                },
            ],
            series: [
                {},
                {
                    label: seriesLabel,
                    stroke: lineColor,
                    width: 2,
                    points: { show: false },
                    value: (_u, v) => (Number.isFinite(v) ? v.toFixed(1) : '—'),
                },
            ],
        };
    }

    function createPlot() {
        if (!chart.value) return;

        plot?.destroy();
        regionsPlugin.setRegions(props.bands);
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

    watch(() => props.bands, (bands) => {
        regionsPlugin.setRegions(bands);
    });

    // ### END WATCHERS ###

</script>

<template>
    <div class="w-full rounded-lg border border-gray-200 bg-white p-2 shadow-sm dark:border-gray-800 dark:bg-black sm:p-3">
        <div class="relative w-full">
            <div
                ref="chart"
                class="live-chart w-full"
                role="img"
                :aria-label="`Live ${label} chart`"
            ></div>
            <div
                v-if="isEmpty"
                class="pointer-events-none absolute inset-0 flex items-center justify-center text-xs text-gray-500 dark:text-gray-400"
            >
                Waiting for live data…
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
