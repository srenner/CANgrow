export interface PlantLiveReading {
  plant_id: number;
  soil_moisture: number | null;
  soil_moisture_percent: number | null;
  soil_temperature: number | null;
  sensor_fault: boolean;
  datetime: number;
}
