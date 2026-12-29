import uPlot from 'uplot';

/** A shaded horizontal value range on the chart's Y axis. */
export interface ValueBand {
    min: number;
    max: number;
    color: string;
    /** Scale key to read the band values from. */
    scale?: string;
    /** Minimum extra axis space beyond each edge of the band. */
    padding?: number;
}

export interface ValueBandsPlugin extends uPlot.Plugin {
    setBands(bands: readonly ValueBand[]): void;
}

/**
 * Paints translucent horizontal value bands behind the grid and series.
 *
 * Uses the same `drawClear` hook and device-pixel coordinates as the time
 * region plugin, so bands sit under the plotted lines.
 */
export function valueBandsPlugin(initial: readonly ValueBand[] = []): ValueBandsPlugin {
    let bands = initial;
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
                if (!bands.length) return;
                const { ctx, bbox } = u;
                for (const band of bands) {
                    const scaleKey = band.scale ?? 'y';
                    const scale = u.scales[scaleKey];
                    if (!scale || scale.min == null || scale.max == null) continue;

                    const top = u.valToPos(band.max, scaleKey, true);
                    const bottom = u.valToPos(band.min, scaleKey, true);
                    const y = Math.min(top, bottom);
                    const height = Math.abs(bottom - top);
                    if (height <= 0) continue;

                    ctx.fillStyle = band.color;
                    ctx.fillRect(bbox.left, y, bbox.width, height);
                }
            },
        },
        setBands(next) {
            bands = next;
            plot?.redraw(false);
        },
    };
}
