import uPlot from 'uplot';

/** A shaded vertical slice on the chart's time axis, in epoch milliseconds. */
export interface TimeRegion {
    start: number;
    end: number;
    color: string;
    /**
     * When set, the region is drawn as a strip this many CSS pixels tall, in the
     * gutter above the plot area instead of filling the plot height. Reserve
     * room for it with `stripGutterPx` as the chart's top padding.
     */
    topStripPx?: number;
    /**
     * Distance in CSS pixels from the top of the strip gutter to the top of the
     * strip. Only meaningful together with `topStripPx`; lets several strips
     * stack in rows.
     */
    topOffsetPx?: number;
}

export interface TimeRegionsPlugin extends uPlot.Plugin {
    setRegions(regions: readonly TimeRegion[]): void;
}

/**
 * Height in CSS pixels of the gutter needed above the plot area to hold every
 * strip region, or 0 when no region uses `topStripPx`. Pass the result as the
 * chart's top padding so strips never cover the series.
 */
export function stripGutterPx(regions: readonly TimeRegion[]): number {
    let gutter = 0;
    for (const region of regions) {
        if (region.topStripPx == null) continue;
        gutter = Math.max(gutter, (region.topOffsetPx ?? 0) + region.topStripPx);
    }
    return gutter;
}

/**
 * Paints translucent vertical slices behind the grid and series.
 *
 * uPlot's native `bands` only fills between data series, so time ranges are
 * drawn from the `drawClear` hook instead. The canvas context and `u.bbox` use
 * device pixels while `valToPos(..., false)` returns CSS pixels, so positions
 * are requested with `can = true` to avoid DPR scaling bugs.
 */
export function timeRegionsPlugin(initial: readonly TimeRegion[] = []): TimeRegionsPlugin {
    let regions = initial;
    let plot: uPlot | null = null;

    return {
        hooks: {
            init: (u) => {
                plot = u;
            },
            destroy: () => {
                plot = null;
            },
            drawClear: (u) => {
                if (!regions.length) return;

                const min = u.scales.x?.min;
                const max = u.scales.x?.max;
                if (min == null || max == null) return;

                const { ctx, bbox } = u;
                const gutter = stripGutterPx(regions) * uPlot.pxRatio;
                for (const region of regions) {
                    const start = region.start / 1000;
                    const end = region.end / 1000;
                    if (end < min || start > max) continue;

                    const left = u.valToPos(Math.max(start, min), 'x', true);
                    const right = u.valToPos(Math.min(end, max), 'x', true);
                    const width = right - left;
                    if (width <= 0) continue;

                    const offset = (region.topOffsetPx ?? 0) * uPlot.pxRatio;
                    const height = region.topStripPx != null
                        ? Math.max(0, Math.min(region.topStripPx * uPlot.pxRatio, bbox.top))
                        : bbox.height;

                    ctx.fillStyle = region.color;
                    if (region.topStripPx != null) {
                        // Strips live in the gutter reserved above the plot area.
                        ctx.fillRect(left, bbox.top - gutter + offset, width, height);
                    } else {
                        ctx.fillRect(left, bbox.top, width, height);
                    }
                }
            },
        },
        setRegions(next) {
            regions = next;
            plot?.redraw(false); // repaints without re-pinning the x-scale.
        },
    };
}
