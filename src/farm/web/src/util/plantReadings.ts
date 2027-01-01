export interface PlantLiveReading {
  plant_id: number;
  soil_moisture: number | null;
  soil_moisture_percent: number | null;
  soil_temperature: number | null;
  sensor_fault: boolean;
  flow_stalled: boolean;
  datetime: number;
}

export function formatSoilMoisture(value: number | null | undefined): string {
  return value == null ? '—' : Math.round(value).toString();
}
