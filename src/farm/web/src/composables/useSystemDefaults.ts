import { computed, ref } from 'vue';
import { System as SystemService } from '@/api/sdk.gen';
import type { SystemDefaultsPublic } from '@/api/types.gen';

type SystemDefaults = Required<SystemDefaultsPublic>;

// Used only until `/system/defaults` responds or if the request fails.
const FALLBACK_TARGET_TEMPERATURE = 25;
const FALLBACK_TARGET_HUMIDITY = 60;

const FALLBACK_DEFAULTS: SystemDefaults = {
  target_temperature: FALLBACK_TARGET_TEMPERATURE,
  temperature_tolerance: 3,
  target_humidity: FALLBACK_TARGET_HUMIDITY,
  humidity_tolerance: 5,
  light_band_value: 1,
};

const defaults = ref<SystemDefaults>({ ...FALLBACK_DEFAULTS });
const loaded = ref(false);

const targetTemperature = computed(
  () => defaults.value.target_temperature ?? FALLBACK_TARGET_TEMPERATURE,
);
const targetHumidity = computed(
  () => defaults.value.target_humidity ?? FALLBACK_TARGET_HUMIDITY,
);

let request: Promise<void> | null = null;

function load(): Promise<void> {
  if (request) return request;

  request = SystemService.getSystemDefaults()
    .then(({ data }) => {
      if (data) defaults.value = { ...FALLBACK_DEFAULTS, ...data };
    })
    .catch(() => {
      // Keep the local fallbacks; the editor still works offline.
    })
    .finally(() => {
      loaded.value = true;
      request = null;
    });

  return request;
}

export function useSystemDefaults() {
  if (!loaded.value && !request) {
    void load();
  }

  return { defaults, loaded, targetTemperature, targetHumidity, reload: load };
}
