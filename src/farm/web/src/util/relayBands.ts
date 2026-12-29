import type { EnvironmentHistoryPublic } from '@/api/types.gen';
import type { TimeRegion } from '@/components/charts/timeRegionsPlugin';

const RELAY_STRIP_PX = 14;
const RELAY_ROW_GAP_PX = 2;

type Relay = 'light' | 'heat';

const RELAY_ROWS: { relay: Relay; topOffsetPx: number }[] = [
  { relay: 'light', topOffsetPx: 0 },
  { relay: 'heat', topOffsetPx: RELAY_STRIP_PX + RELAY_ROW_GAP_PX },
];

export function relayBandColors(isDark: boolean): { light: string; heat: string } {
  return isDark
    ? { light: 'rgba(251, 191, 36, 0.18)', heat: 'rgba(248, 32, 32, 0.16)' }
    : { light: 'rgba(251, 191, 36, 0.38)', heat: 'rgba(239, 68, 68, 0.26)' };
}

/** Merge adjacent active relay samples into continuous top-strip time bands. */
export function buildRelayBands(
  records: EnvironmentHistoryPublic[],
  isDark: boolean,
): TimeRegion[] {
  const bands: TimeRegion[] = [];
  const colors = relayBandColors(isDark);

  for (const row of RELAY_ROWS) {
    let run: { start: number; end: number } | null = null;

    function flush() {
      if (!run) return;
      bands.push({
        start: run.start,
        end: run.end,
        topStripPx: RELAY_STRIP_PX,
        topOffsetPx: row.topOffsetPx,
        color: colors[row.relay],
      });
      run = null;
    }

    for (let i = 0; i < records.length; i += 1) {
      const record = records[i]!;
      const active = row.relay === 'light' ? record.light_status : record.heat_status;

      if (!active) {
        flush();
        continue;
      }

      const next = records[i + 1];
      const previous = records[i - 1];
      const interval = previous ? record.datetime - previous.datetime : 1000;
      const end = next ? next.datetime : record.datetime + Math.max(interval, 1000);

      if (run && run.end === record.datetime) {
        run.end = end;
      } else {
        flush();
        run = { start: record.datetime, end };
      }
    }

    flush();
  }

  return bands;
}
