import uPlot from 'uplot';

/** A shaded vertical slice on the chart's time axis, in epoch milliseconds. */
export interface TimeRegion {
    start: number;
    end: number;
    /** Any CSS color; use a translucent one so the series stays readable. */
    color: string;
    /**
     * When set, the region is filled with equal diagonal stripes alternating
     * `color` and `stripeColor`. Useful for "both states on" overlaps so they
     * do not composite into a muddy third color.
     */
    stripeColor?: string;
    /**
     * When set, the region is drawn as a strip this many CSS pixels tall,
     * anchored to the top of the plot area instead of filling its height.
     */
    topStripPx?: number;
}

export interface TimeRegionsPlugin extends uPlot.Plugin {
    /** Replace the regions and repaint the chart. */
    setRegions(regions: readonly TimeRegion[]): void;
}

/** Pattern tile side, in device pixels (the canvas works in device pixels). */
const STRIPE_TILE = 20;

/**
 * Builds a seamless 45° stripe tile with *both* colors drawn on transparent
 * background. The two fills are complementary, so no pixel is composited twice
 * and each stripe keeps its own alpha.
 */
function createStripePattern(
    ctx: CanvasRenderingContext2D,
    color: string,
    stripeColor: string,
): CanvasPattern | null {
    const tile = document.createElement('canvas');
    tile.width = STRIPE_TILE;
    tile.height = STRIPE_TILE;

    const tileCtx = tile.getContext('2d');
    if (!tileCtx) return null;

    const size = STRIPE_TILE;
    const half = size / 2;

    // Regions where (x + y) mod size < half.
    tileCtx.fillStyle = color;
    tileCtx.beginPath();
    tileCtx.moveTo(0, 0);
    tileCtx.lineTo(half, 0);
    tileCtx.lineTo(0, half);
    tileCtx.closePath();
    tileCtx.moveTo(size, 0);
    tileCtx.lineTo(size, half);
    tileCtx.lineTo(half, size);
    tileCtx.lineTo(0, size);
    tileCtx.closePath();
    tileCtx.fill();

    // Complementary regions, so the two colors never overlap.
    tileCtx.fillStyle = stripeColor;
    tileCtx.beginPath();
    tileCtx.moveTo(half, 0);
    tileCtx.lineTo(size, 0);
    tileCtx.lineTo(0, size);
    tileCtx.lineTo(0, half);
    tileCtx.closePath();
    tileCtx.moveTo(size, half);
    tileCtx.lineTo(size, size);
    tileCtx.lineTo(half, size);
    tileCtx.closePath();
    tileCtx.fill();

    return ctx.createPattern(tile, 'repeat');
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

    // Patterns belong to the canvas that created them; drop the cache when the
    // plot is re-created (e.g. on a theme change).
    let patternContext: CanvasRenderingContext2D | null = null;
    const patterns = new Map<string, CanvasPattern>();

    function fillFor(ctx: CanvasRenderingContext2D, region: TimeRegion): string | CanvasPattern {
        if (!region.stripeColor) return region.color;

        if (patternContext !== ctx) {
            patterns.clear();
            patternContext = ctx;
        }

        const key = `${region.color}|${region.stripeColor}`;
        let pattern = patterns.get(key);
        if (!pattern) {
            const created = createStripePattern(ctx, region.color, region.stripeColor);
            if (!created) return region.color;
            patterns.set(key, created);
            pattern = created;
        }
        return pattern;
    }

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
                for (const region of regions) {
                    const start = region.start / 1000;
                    const end = region.end / 1000;
                    if (end < min || start > max) continue;

                    const left = u.valToPos(Math.max(start, min), 'x', true);
                    const right = u.valToPos(Math.min(end, max), 'x', true);
                    const width = right - left;
                    if (width <= 0) continue;

                    const height = region.topStripPx != null
                        ? Math.min(region.topStripPx * uPlot.pxRatio, bbox.height)
                        : bbox.height;

                    ctx.fillStyle = fillFor(ctx, region);
                    ctx.fillRect(left, bbox.top, width, height);
                }
            },
        },
        setRegions(next) {
            regions = next;
            // `redraw(false)` repaints without re-pinning the x-scale.
            plot?.redraw(false);
        },
    };
}
