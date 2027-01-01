<script setup lang="ts">
import { computed, onMounted, ref, watch, type Ref } from 'vue';
import type {
  BoardDefaultPins,
  BoardInfo,
  FirmwareReleasePublic,
  NodeConfigInput,
} from '@/api/types.gen';
import { Firmware as FirmwareService } from '@/api/sdk.gen';
import { apiErrorMessage } from '@/util/apiError';
import { downloadBase64File } from '@/util/firmwareDownload';

const emit = defineEmits<{
  close: [];
}>();

const boards = ref<BoardInfo[]>([]);
const releases = ref<FirmwareReleasePublic[]>([]);
const loadingBoards = ref(true);
const loadingReleases = ref(false);
const busy = ref(false);
const error = ref<string | null>(null);
const success = ref<string | null>(null);

const selectedBoardId = ref('');
const nodeType = ref<'environment' | 'plant' | null>(null);
const relayActiveLow = ref<boolean | null>(null);
const releaseFilename = ref('');

const lightEnabled = ref(false);
const heatEnabled = ref(false);
const humidityEnabled = ref(false);
const lightPin = ref('');
const heatPin = ref('');
const humidityPin = ref('');
const valveEnabled = ref(false);
const flowEnabled = ref(false);
const valvePin = ref('');
const flowPin = ref('');
const pwmOutputs = ref<Array<{ name: string; pin: string }>>([]);

const board = computed(
  () => boards.value.find((item) => item.board_id === selectedBoardId.value) ?? null,
);
const pins = computed(() => board.value?.pins ?? []);
const pwmPins = computed(() => pins.value.filter((pin) => pin.pwm !== false));

type BoardPinField = keyof BoardDefaultPins;

function defaultPin(field: BoardPinField): string {
  return board.value?.default_pins?.[field] ?? '';
}

function applyDefaultPin(enabled: boolean, pin: Ref<string>, field: BoardPinField): void {
  if (enabled && !pin.value) pin.value = defaultPin(field);
}

function resetPinsToBoardDefaults(): void {
  lightPin.value = lightEnabled.value ? defaultPin('light_relay_pin') : '';
  heatPin.value = heatEnabled.value ? defaultPin('heat_relay_pin') : '';
  humidityPin.value = humidityEnabled.value ? defaultPin('humidity_relay_pin') : '';
  valvePin.value = valveEnabled.value ? defaultPin('valve_pin') : '';
  flowPin.value = flowEnabled.value ? defaultPin('flow_meter_pin') : '';
}

function applyBoardDefaults(): void {
  relayActiveLow.value = board.value?.default_relay_active_low ?? null;
  resetPinsToBoardDefaults();
}

watch(selectedBoardId, applyBoardDefaults);
watch(lightEnabled, (enabled) => applyDefaultPin(enabled, lightPin, 'light_relay_pin'));
watch(heatEnabled, (enabled) => applyDefaultPin(enabled, heatPin, 'heat_relay_pin'));
watch(humidityEnabled, (enabled) => applyDefaultPin(enabled, humidityPin, 'humidity_relay_pin'));
watch(valveEnabled, (enabled) => applyDefaultPin(enabled, valvePin, 'valve_pin'));
watch(flowEnabled, (enabled) => applyDefaultPin(enabled, flowPin, 'flow_meter_pin'));

function addPwmOutput(): void {
  pwmOutputs.value.push({ name: '', pin: '' });
}

function removePwmOutput(index: number): void {
  pwmOutputs.value.splice(index, 1);
}

function selectedPins(excludeKey: string, currentPin: string): Set<string> {
  const used = new Set<string>();
  const add = (key: string, enabled: boolean, pin: string) => {
    if (enabled && pin && !(key === excludeKey && pin === currentPin)) used.add(pin);
  };
  if (nodeType.value === 'environment') {
    add('light', lightEnabled.value, lightPin.value);
    add('heat', heatEnabled.value, heatPin.value);
    add('humidity', humidityEnabled.value, humidityPin.value);
  } else if (nodeType.value === 'plant') {
    add('valve', valveEnabled.value, valvePin.value);
    add('flow', flowEnabled.value, flowPin.value);
  }
  pwmOutputs.value.forEach((output, index) => {
    if (output.pin && !(`pwm-${index}` === excludeKey && output.pin === currentPin)) {
      used.add(output.pin);
    }
  });
  return used;
}

function pinAllowed(pin: string, key: string, currentPin: string): boolean {
  return !selectedPins(key, currentPin).has(pin);
}

async function loadBoards(): Promise<void> {
  loadingBoards.value = true;
  error.value = null;
  try {
    const { data, error: requestError } = await FirmwareService.listFirmwareBoards();
    if (requestError) throw requestError;
    boards.value = data ?? [];
    if (!boards.value.some((item) => item.board_id === selectedBoardId.value)) {
      selectedBoardId.value = boards.value[0]?.board_id ?? '';
    }
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to load the board catalog.');
  } finally {
    loadingBoards.value = false;
  }
}

async function loadReleases(): Promise<void> {
  if (nodeType.value == null) {
    releases.value = [];
    releaseFilename.value = '';
    return;
  }
  loadingReleases.value = true;
  error.value = null;
  try {
    const { data, error: requestError } = await FirmwareService.listFirmwareReleases({
      query: { nodeType: nodeType.value },
    });
    if (requestError) throw requestError;
    releases.value = data ?? [];
    if (!releases.value.some((release) => release.filename === releaseFilename.value)) {
      releaseFilename.value = releases.value[0]?.filename ?? '';
    }
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to load firmware releases.');
  } finally {
    loadingReleases.value = false;
  }
}

function chooseNodeType(type: 'environment' | 'plant'): void {
  if (nodeType.value === type) return;
  nodeType.value = type;
  releaseFilename.value = '';
  success.value = null;
  void loadReleases();
}

function validateAndBuild(): NodeConfigInput | null {
  if (nodeType.value == null) {
    error.value = 'Choose a node type first.';
    return null;
  }
  if (board.value == null) {
    error.value = 'Choose a supported board.';
    return null;
  }
  if (!releaseFilename.value) {
    error.value = 'Choose a firmware release. Upload one first if the list is empty.';
    return null;
  }
  if (relayActiveLow.value == null) {
    error.value = 'Choose active-high or active-low for the relay trigger.';
    return null;
  }

  const chosen: Array<{ label: string; pin: string }> = [];
  const addPin = (label: string, enabled: boolean, pin: string) => {
    if (!enabled) return;
    if (!pin) throw new Error(`${label} needs a pin.`);
    chosen.push({ label, pin });
  };
  try {
    if (nodeType.value === 'environment') {
      addPin('Light relay', lightEnabled.value, lightPin.value);
      addPin('Heat relay', heatEnabled.value, heatPin.value);
      addPin('Humidity relay', humidityEnabled.value, humidityPin.value);
    } else {
      addPin('Water valve', valveEnabled.value, valvePin.value);
      addPin('Flow meter', flowEnabled.value, flowPin.value);
    }
    const pwmNames = new Set<string>();
    pwmOutputs.value.forEach((output, index) => {
      const name = output.name.trim();
      if (!name) throw new Error(`PWM output ${index + 1} needs a name.`);
      if (pwmNames.has(name.toLowerCase())) {
        throw new Error(`PWM output name ${name} is used more than once.`);
      }
      pwmNames.add(name.toLowerCase());
      if (!output.pin) throw new Error(`PWM output ${name} needs a pin.`);
      if (!pwmPins.value.some((pin) => pin.pin === output.pin)) {
        throw new Error(`Pin ${output.pin} is not PWM capable.`);
      }
      chosen.push({ label: `PWM output ${name}`, pin: output.pin });
    });
    const seen = new Set<string>();
    for (const entry of chosen) {
      if (!pins.value.some((pin) => pin.pin === entry.pin)) {
        throw new Error(`${entry.label} pin ${entry.pin} is not available on this board.`);
      }
      if (seen.has(entry.pin)) {
        throw new Error(`Pin ${entry.pin} is assigned more than once.`);
      }
      seen.add(entry.pin);
    }
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Invalid configuration.';
    return null;
  }

  return {
    node_type: nodeType.value,
    board_id: board.value.board_id,
    relay_active_low: relayActiveLow.value,
    light_relay_pin: nodeType.value === 'environment' && lightEnabled.value ? lightPin.value : null,
    heat_relay_pin: nodeType.value === 'environment' && heatEnabled.value ? heatPin.value : null,
    humidity_relay_pin:
      nodeType.value === 'environment' && humidityEnabled.value ? humidityPin.value : null,
    valve_pin: nodeType.value === 'plant' && valveEnabled.value ? valvePin.value : null,
    flow_meter_pin: nodeType.value === 'plant' && flowEnabled.value ? flowPin.value : null,
    pwm_outputs: pwmOutputs.value.map((output) => ({
      name: output.name.trim(),
      pin: output.pin,
    })),
    release_filename: releaseFilename.value,
  };
}

async function downloadFirmware(): Promise<void> {
  error.value = null;
  success.value = null;
  const config = validateAndBuild();
  if (config == null) return;

  busy.value = true;
  try {
    const { data, error: requestError } = await FirmwareService.buildFirmwareInstaller({
      body: config,
    });
    if (requestError) throw requestError;
    if (!data) throw new Error('Firmware response was empty.');
    downloadBase64File(data.filename, data.content_base64);
    success.value =
      'Firmware zip downloaded. Connect the node to your computer, unzip it, and run install.py.';
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to build the firmware installer.');
  } finally {
    busy.value = false;
  }
}

onMounted(() => {
  void loadBoards();
});
</script>

<template>
  <section class="space-y-4 rounded-md border border-emerald-200 bg-emerald-50/40 p-3 dark:border-emerald-900/60 dark:bg-emerald-950/20">
    <div class="flex flex-wrap items-start justify-between gap-2">
      <div>
        <h3 class="text-sm font-semibold text-gray-900 dark:text-gray-100">Build node firmware</h3>
        <p class="text-xs text-gray-600 dark:text-gray-400">
          Fill in the node wiring, download the installer, then flash it over USB.
        </p>
      </div>
      <button
        type="button"
        class="text-sm font-medium text-gray-600 hover:underline disabled:opacity-60 dark:text-gray-300"
        :disabled="busy"
        @click="emit('close')"
      >
        Close
      </button>
    </div>

    <p
      v-if="error"
      class="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300"
    >
      {{ error }}
    </p>
    <p
      v-if="success"
      class="rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-700 dark:border-emerald-900/60 dark:bg-emerald-950/40 dark:text-emerald-300"
    >
      {{ success }}
    </p>

    <div class="space-y-2">
      <p class="text-sm font-medium text-gray-800 dark:text-gray-200">Node type</p>
      <div class="flex flex-wrap gap-2">
        <button
          type="button"
          class="rounded-md border px-3 py-1.5 text-sm font-medium disabled:opacity-60"
          :class="
            nodeType === 'environment'
              ? 'border-emerald-600 bg-emerald-600 text-white'
              : 'border-gray-300 bg-white text-gray-700 hover:bg-gray-50 dark:border-gray-700 dark:bg-gray-900 dark:text-gray-200 dark:hover:bg-gray-800'
          "
          :disabled="busy"
          @click="chooseNodeType('environment')"
        >
          Environment Controller
        </button>
        <button
          type="button"
          class="rounded-md border px-3 py-1.5 text-sm font-medium disabled:opacity-60"
          :class="
            nodeType === 'plant'
              ? 'border-emerald-600 bg-emerald-600 text-white'
              : 'border-gray-300 bg-white text-gray-700 hover:bg-gray-50 dark:border-gray-700 dark:bg-gray-900 dark:text-gray-200 dark:hover:bg-gray-800'
          "
          :disabled="busy"
          @click="chooseNodeType('plant')"
        >
          Plant Monitor
        </button>
      </div>
    </div>

    <p v-if="loadingBoards" class="text-sm text-gray-500 dark:text-gray-400">Loading board catalog…</p>
    <p
      v-else-if="!boards.length"
      class="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300"
    >
      The farm board catalog is empty.
    </p>
    <template v-else>
      <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
        Board
        <select
          v-model="selectedBoardId"
          class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 text-sm dark:border-gray-700 dark:bg-gray-800"
          :disabled="busy || loadingBoards"
        >
          <option v-for="item in boards" :key="item.board_id" :value="item.board_id">
            {{ item.name }} ({{ item.board_id }})
          </option>
        </select>
      </label>
    </template>

    <template v-if="nodeType && board">
      <fieldset class="space-y-2">
        <legend class="text-sm font-medium text-gray-800 dark:text-gray-200">Relay trigger type</legend>
        <div class="flex flex-wrap gap-4 text-sm">
          <label class="inline-flex items-center gap-2 text-gray-700 dark:text-gray-200">
            <input v-model="relayActiveLow" type="radio" name="relay-trigger" :value="false" :disabled="busy" />
            Active-high
          </label>
          <label class="inline-flex items-center gap-2 text-gray-700 dark:text-gray-200">
            <input v-model="relayActiveLow" type="radio" name="relay-trigger" :value="true" :disabled="busy" />
            Active-low
          </label>
        </div>
      </fieldset>

      <fieldset class="space-y-3">
        <legend class="text-sm font-medium text-gray-800 dark:text-gray-200">Capabilities</legend>
        <template v-if="nodeType === 'environment'">
          <div class="flex flex-wrap items-center gap-3 text-sm">
            <label class="inline-flex items-center gap-2 text-gray-700 dark:text-gray-200">
              <input v-model="lightEnabled" type="checkbox" :disabled="busy" />
              Light relay
            </label>
            <select
              v-if="lightEnabled"
              v-model="lightPin"
              aria-label="Light relay pin"
              class="rounded-md border border-gray-300 bg-white px-2 py-1 text-sm dark:border-gray-700 dark:bg-gray-800"
              :disabled="busy"
            >
              <option value="">Choose pin</option>
              <option v-for="pin in pins" :key="pin.pin" :value="pin.pin" :disabled="!pinAllowed(pin.pin, 'light', lightPin)">
                {{ pin.pin }}{{ pin.note ? ` — ${pin.note}` : '' }}
              </option>
            </select>
          </div>
          <div class="flex flex-wrap items-center gap-3 text-sm">
            <label class="inline-flex items-center gap-2 text-gray-700 dark:text-gray-200">
              <input v-model="heatEnabled" type="checkbox" :disabled="busy" />
              Heat relay
            </label>
            <select
              v-if="heatEnabled"
              v-model="heatPin"
              aria-label="Heat relay pin"
              class="rounded-md border border-gray-300 bg-white px-2 py-1 text-sm dark:border-gray-700 dark:bg-gray-800"
              :disabled="busy"
            >
              <option value="">Choose pin</option>
              <option v-for="pin in pins" :key="pin.pin" :value="pin.pin" :disabled="!pinAllowed(pin.pin, 'heat', heatPin)">
                {{ pin.pin }}{{ pin.note ? ` — ${pin.note}` : '' }}
              </option>
            </select>
          </div>
          <div class="flex flex-wrap items-center gap-3 text-sm">
            <label class="inline-flex items-center gap-2 text-gray-700 dark:text-gray-200">
              <input v-model="humidityEnabled" type="checkbox" :disabled="busy" />
              Humidity relay
            </label>
            <select
              v-if="humidityEnabled"
              v-model="humidityPin"
              aria-label="Humidity relay pin"
              class="rounded-md border border-gray-300 bg-white px-2 py-1 text-sm dark:border-gray-700 dark:bg-gray-800"
              :disabled="busy"
            >
              <option value="">Choose pin</option>
              <option v-for="pin in pins" :key="pin.pin" :value="pin.pin" :disabled="!pinAllowed(pin.pin, 'humidity', humidityPin)">
                {{ pin.pin }}{{ pin.note ? ` — ${pin.note}` : '' }}
              </option>
            </select>
          </div>
        </template>
        <template v-else>
          <div class="flex flex-wrap items-center gap-3 text-sm">
            <label class="inline-flex items-center gap-2 text-gray-700 dark:text-gray-200">
              <input v-model="valveEnabled" type="checkbox" :disabled="busy" />
              Water valve
            </label>
            <select
              v-if="valveEnabled"
              v-model="valvePin"
              aria-label="Water valve pin"
              class="rounded-md border border-gray-300 bg-white px-2 py-1 text-sm dark:border-gray-700 dark:bg-gray-800"
              :disabled="busy"
            >
              <option value="">Choose pin</option>
              <option v-for="pin in pins" :key="pin.pin" :value="pin.pin" :disabled="!pinAllowed(pin.pin, 'valve', valvePin)">
                {{ pin.pin }}{{ pin.note ? ` — ${pin.note}` : '' }}
              </option>
            </select>
          </div>
          <div class="flex flex-wrap items-center gap-3 text-sm">
            <label class="inline-flex items-center gap-2 text-gray-700 dark:text-gray-200">
              <input v-model="flowEnabled" type="checkbox" :disabled="busy" />
              Water flow meter
            </label>
            <select
              v-if="flowEnabled"
              v-model="flowPin"
              aria-label="Flow meter pin"
              class="rounded-md border border-gray-300 bg-white px-2 py-1 text-sm dark:border-gray-700 dark:bg-gray-800"
              :disabled="busy"
            >
              <option value="">Choose pin</option>
              <option v-for="pin in pins" :key="pin.pin" :value="pin.pin" :disabled="!pinAllowed(pin.pin, 'flow', flowPin)">
                {{ pin.pin }}{{ pin.note ? ` — ${pin.note}` : '' }}
              </option>
            </select>
          </div>
        </template>

        <div class="space-y-2">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="text-sm text-gray-700 dark:text-gray-200">PWM outputs</span>
            <button
              type="button"
              class="rounded-md border border-gray-300 px-2 py-1 text-xs font-medium text-gray-700 hover:bg-white disabled:opacity-60 dark:border-gray-700 dark:text-gray-200 dark:hover:bg-gray-800"
              :disabled="busy"
              @click="addPwmOutput"
            >
              Add PWM output
            </button>
          </div>
          <p v-if="!pwmOutputs.length" class="text-xs text-gray-500 dark:text-gray-400">
            No PWM outputs configured.
          </p>
          <div
            v-for="(output, index) in pwmOutputs"
            :key="index"
            class="flex flex-wrap items-center gap-2"
          >
            <input
              v-model="output.name"
              type="text"
              :aria-label="`PWM output ${index + 1} name`"
              placeholder="Name (e.g. fan)"
              class="w-36 rounded-md border border-gray-300 bg-white px-2 py-1 text-sm dark:border-gray-700 dark:bg-gray-800"
              :disabled="busy"
            />
            <select
              v-model="output.pin"
              :aria-label="`PWM output ${index + 1} pin`"
              class="rounded-md border border-gray-300 bg-white px-2 py-1 text-sm dark:border-gray-700 dark:bg-gray-800"
              :disabled="busy"
            >
              <option value="">Choose PWM pin</option>
              <option
                v-for="pin in pwmPins"
                :key="pin.pin"
                :value="pin.pin"
                :disabled="!pinAllowed(pin.pin, `pwm-${index}`, output.pin)"
              >
                {{ pin.pin }}{{ pin.note ? ` — ${pin.note}` : '' }}
              </option>
            </select>
            <button
              type="button"
              class="text-xs font-medium text-red-700 hover:underline dark:text-red-300"
              :disabled="busy"
              @click="removePwmOutput(index)"
            >
              Remove
            </button>
          </div>
        </div>
      </fieldset>

      <label class="block text-sm font-medium text-gray-700 dark:text-gray-200">
        Firmware release
        <select
          v-model="releaseFilename"
          class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 text-sm dark:border-gray-700 dark:bg-gray-800"
          :disabled="busy || loadingReleases"
        >
          <option v-if="!releases.length" value="">No releases uploaded</option>
          <option v-for="release in releases" :key="release.filename" :value="release.filename">
            {{ release.name }} v{{ release.protocol_version }}.{{ release.build_seq }}
          </option>
        </select>
      </label>
      <p v-if="!loadingReleases && !releases.length" class="text-xs text-amber-700 dark:text-amber-300">
        Upload a firmware release above before building.
      </p>

      <div class="flex flex-wrap items-center gap-2">
        <button
          type="button"
          class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
          :disabled="busy || loadingBoards || loadingReleases || !board || !releaseFilename"
          @click="downloadFirmware"
        >
          {{ busy ? 'Building firmware…' : 'Download firmware' }}
        </button>
        <button
          type="button"
          class="text-sm font-medium text-gray-600 hover:underline disabled:opacity-60 dark:text-gray-300"
          :disabled="busy"
          @click="emit('close')"
        >
          Cancel
        </button>
      </div>
    </template>

    <button
      v-if="!nodeType"
      type="button"
      class="text-sm font-medium text-gray-600 hover:underline dark:text-gray-300"
      @click="emit('close')"
    >
      Cancel
    </button>
  </section>
</template>

<style scoped></style>
