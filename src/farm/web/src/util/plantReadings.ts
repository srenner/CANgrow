export interface PlantLiveReading {
  plant_id: number;
  soil_moisture: number | null;
  soil_moisture_percent: number | null;
  soil_temperature: number | null;
  sensor_fault: boolean;
  datetime: number;
}

export function roundSoilMoisture(value: number): number {
  return Math.round(value / 25) * 25;
}

export function formatSoilMoisture(value: number | null | undefined): string {
  return value == null ? '—' : roundSoilMoisture(value).toString();
}
