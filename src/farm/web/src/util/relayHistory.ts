import type { AlignedData } from 'uplot';
import type { EnvironmentHistoryPublic } from '@/api/types.gen';

export type RelayField = 'light_status' | 'heat_status';

export interface RelayUtilization {
  onRecords: number;
  totalRecords: number;
  percent: number | null;
}

/** Share of recorded minutes where the relay was on. */
export function relayUtilization(
  records: EnvironmentHistoryPublic[],
  field: RelayField,
): RelayUtilization {
  let onRecords = 0;
  let totalRecords = 0;
  for (const record of records) {
    const value = record[field];
    if (value == null) continue;
    totalRecords += 1;
    if (value) onRecords += 1;
  }
  return {
    onRecords,
    totalRecords,
    percent: totalRecords ? (onRecords / totalRecords) * 100 : null,
  };
}

/** Binary step-chart data in canonical milliseconds; expects ascending records. */
export function buildRelayChartData(
  records: EnvironmentHistoryPublic[],
): AlignedData {
  return [
    records.map((record) => record.datetime),
    records.map((record) => (
      record.light_status == null ? null : record.light_status ? 1 : 0
    )),
    records.map((record) => (
      record.heat_status == null ? null : record.heat_status ? 1 : 0
    )),
  ] as AlignedData;
}
