<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import type {
  EnvironmentScheduleUpdate,
  EnvironmentTargetPublic,
  ScheduleBandInput,
} from '@/api/types.gen';
import { EnvironmentSchedule as EnvironmentScheduleService } from '@/api/sdk.gen';
import { useSystemDefaults } from '@/composables/useSystemDefaults';
import { apiErrorMessage } from '@/util/apiError';

const props = defineProps<{
  profileId: number;
  temperature?: number | null;
  humidity?: number | null;
}>();

const emit = defineEmits<{ saved: [] }>();

type Kind = 'light' | 'temperature' | 'humidity';
type BandKey = number;

interface BandDraft extends ScheduleBandInput {
  key: BandKey;
  id?: number;
}

const MINUTES_PER_DAY = 24 * 60;

const { defaults, targetTemperature, targetHumidity } = useSystemDefaults();

const days = [
  { value: 0, label: 'Monday', short: 'Mon' },
  { value: 1, label: 'Tuesday', short: 'Tue' },
  { value: 2, label: 'Wednesday', short: 'Wed' },
  { value: 3, label: 'Thursday', short: 'Thu' },
  { value: 4, label: 'Friday', short: 'Fri' },
  { value: 5, label: 'Saturday', short: 'Sat' },
  { value: 6, label: 'Sunday', short: 'Sun' },
] as const;

const kinds: { value: Kind; label: string; color: string }[] = [
  { value: 'light', label: 'Light', color: 'bg-amber-400/80 border-amber-500' },
  { value: 'temperature', label: 'Temp', color: 'bg-rose-400/70 border-rose-500' },
  { value: 'humidity', label: 'Humidity', color: 'bg-sky-400/70 border-sky-500' },
];

const ticks = [0, 180, 360, 540, 720, 900, 1080, 1260, 1440];

const loading = ref(false);
const loaded = ref(false);
const saving = ref(false);
const error = ref<string | null>(null);
const saved = ref(false);

interface TargetDraft {
  target_temperature: number | null;
  target_humidity: number | null;
}

const targets = ref<TargetDraft>({
  target_temperature: null,
  target_humidity: null,
});

const bands = ref<BandDraft[]>([]);
let nextKey = 1;

function keyFor(): number {
  return nextKey++;
}

function minutesToTime(minutes: number): string {
  const hours = Math.floor(minutes / 60);
  const mins = minutes % 60;
  return `${String(hours).padStart(2, '0')}:${String(mins).padStart(2, '0')}`;
}

function timeToMinutes(value: string): number {
  const [hours, minutes] = value.split(':').map(Number);
  return (hours ?? 0) * 60 + (minutes ?? 0);
}

function tickLabel(minute: number): string {
  return minute === MINUTES_PER_DAY ? '24' : String(minute / 60);
}

function bandStyle(band: BandDraft) {
  return {
    left: `${(band.start_minute / MINUTES_PER_DAY) * 100}%`,
    width: `${((band.end_minute - band.start_minute) / MINUTES_PER_DAY) * 100}%`,
  };
}

function bandsFor(day: number, kind: Kind): BandDraft[] {
  return bands.value
    .filter((band) => band.day === day && band.kind === kind)
    .sort((a, b) => a.start_minute - b.start_minute);
}

function kindColor(kind: string): string {
  return kinds.find((item) => item.value === kind)?.color ?? kinds[0]!.color;
}

function defaultValue(kind: Kind): number {
  if (kind === 'light') return defaults.value.light_band_value;
  if (kind === 'temperature') return targets.value.target_temperature ?? targetTemperature.value;
  return targets.value.target_humidity ?? targetHumidity.value;
}

function addBand(day: number, kind: Kind, startMinute: number): BandDraft {
  const start = Math.min(Math.max(startMinute, 0), MINUTES_PER_DAY - 15);
  const end = start >= MINUTES_PER_DAY / 2 ? MINUTES_PER_DAY : start + 12 * 60;

  const band: BandDraft = {
    key: keyFor(),
    day,
    start_minute: start,
    end_minute: end,
    kind,
    value: defaultValue(kind),
    tolerance: null,
  };
  bands.value.push(band);
  saved.value = false;
  return band;
}

function addBandAt(day: number, kind: Kind, event: MouseEvent): void {
  const track = event.currentTarget as HTMLElement;
  const rect = track.getBoundingClientRect();
  const fraction = rect.width > 0 ? (event.clientX - rect.left) / rect.width : 0;
  const rawMinute = Math.round((fraction * MINUTES_PER_DAY) / 15) * 15;
  openBand(addBand(day, kind, rawMinute));
}

function removeBand(band: BandDraft): void {
  bands.value = bands.value.filter((candidate) => candidate.key !== band.key);
  saved.value = false;
}

const editingBand = ref<BandDraft | null>(null);

const editingDay = computed(
  () => days[editingBand.value?.day ?? 0]?.label ?? '',
);

const editingKind = computed(
  () => kinds.find((kind) => kind.value === editingBand.value?.kind)?.label ?? '',
);

function openBand(band: BandDraft): void {
  editingBand.value = band;
}

function closeBand(): void {
  editingBand.value = null;
}

function deleteEditingBand(): void {
  if (editingBand.value) removeBand(editingBand.value);
  editingBand.value = null;
}

const copySourceDay = ref<number | null>(null);
const copyTargets = ref<number[]>([]);

const copyCandidates = computed(() =>
  days.filter((day) => day.value !== copySourceDay.value),
);

const copySourceLabel = computed(
  () => days[copySourceDay.value ?? 0]?.label ?? '',
);

const allCopySelected = computed(
  () =>
    copyCandidates.value.length > 0 &&
    copyTargets.value.length === copyCandidates.value.length,
);

function openCopyDay(day: number): void {
  copySourceDay.value = day;
  copyTargets.value = [];
}

function closeCopyDay(): void {
  copySourceDay.value = null;
  copyTargets.value = [];
}

function toggleAllCopyDays(): void {
  copyTargets.value = allCopySelected.value
    ? []
    : copyCandidates.value.map((day) => day.value);
}

function applyDayToSelected(): void {
  const sourceDay = copySourceDay.value;
  if (sourceDay == null || copyTargets.value.length === 0) return;

  const targets = new Set(copyTargets.value);
  const sourceBands = bands.value.filter((band) => band.day === sourceDay);
  const kept = bands.value.filter((band) => !targets.has(band.day));
  const copies = sourceBands.flatMap((band) =>
    [...targets].map((day) => ({ ...band, key: keyFor(), id: undefined, day })),
  );

  bands.value = [...kept, ...copies];
  saved.value = false;
  closeCopyDay();
}

type DragMode = 'move' | 'resize-end';

interface BandDrag {
  mode: DragMode;
  band: BandDraft;
  startClientX: number;
  originalStart: number;
  originalEnd: number;
  trackWidth: number;
  pointerId: number;
  captureTarget: HTMLElement;
  moved: boolean;
}

let bandDrag: BandDrag | null = null;
let suppressBarClick = false;

function roundedMinutes(deltaPixels: number, trackWidth: number): number {
  const minutes = (deltaPixels / trackWidth) * MINUTES_PER_DAY;
  return Math.round(minutes / 15) * 15;
}

function startBandDrag(band: BandDraft, mode: DragMode, event: PointerEvent): void {
  const element = event.currentTarget as HTMLElement;
  const track = element.closest<HTMLElement>('[data-band-track]');
  if (!track) return;

  event.stopPropagation();
  if (mode === 'resize-end') event.preventDefault();
  suppressBarClick = false;

  bandDrag = {
    mode,
    band,
    startClientX: event.clientX,
    originalStart: band.start_minute,
    originalEnd: band.end_minute,
    trackWidth: track.getBoundingClientRect().width,
    pointerId: event.pointerId,
    captureTarget: element,
    moved: false,
  };
  element.setPointerCapture(event.pointerId);
  window.addEventListener('pointermove', onBandDragMove);
  window.addEventListener('pointerup', onBandDragEnd, { once: true });
  window.addEventListener('pointercancel', onBandDragEnd, { once: true });
}

function onBandDragMove(event: PointerEvent): void {
  if (!bandDrag || bandDrag.trackWidth <= 0) return;

  const deltaPixels = event.clientX - bandDrag.startClientX;
  if (Math.abs(deltaPixels) > 3) {
    bandDrag.moved = true;
    suppressBarClick = true;
  }
  if (!bandDrag.moved) return;

  const delta = roundedMinutes(deltaPixels, bandDrag.trackWidth);

  if (bandDrag.mode === 'move') {
    const length = bandDrag.originalEnd - bandDrag.originalStart;
    const start = Math.min(Math.max(bandDrag.originalStart + delta, 0), MINUTES_PER_DAY - length);
    bandDrag.band.start_minute = start;
    bandDrag.band.end_minute = start + length;
  } else {
    const end = Math.min(
      Math.max(bandDrag.originalEnd + delta, bandDrag.band.start_minute + 15),
      MINUTES_PER_DAY,
    );
    bandDrag.band.end_minute = end;
  }

  saved.value = false;
}

function onBandDragEnd(): void {
  stopBandDrag();
}

function stopBandDrag(): void {
  const finished = bandDrag;
  if (finished?.captureTarget.hasPointerCapture(finished.pointerId)) {
    finished.captureTarget.releasePointerCapture(finished.pointerId);
  }
  bandDrag = null;
  window.removeEventListener('pointermove', onBandDragMove);
  window.removeEventListener('pointerup', onBandDragEnd);
  window.removeEventListener('pointercancel', onBandDragEnd);
}

function onBarClick(band: BandDraft): void {
  if (suppressBarClick) {
    suppressBarClick = false;
    return;
  }
  openBand(band);
}

onBeforeUnmount(stopBandDrag);

function onTimeInput(band: BandDraft, field: 'start_minute' | 'end_minute', event: Event): void {
  band[field] = timeToMinutes((event.target as HTMLInputElement).value);
  saved.value = false;
}

function endTimeValue(band: BandDraft): string {
  return minutesToTime(band.end_minute === MINUTES_PER_DAY ? 0 : band.end_minute);
}

function onEndTimeInput(band: BandDraft, event: Event): void {
  const minutes = timeToMinutes((event.target as HTMLInputElement).value);
  band.end_minute = minutes === 0 ? MINUTES_PER_DAY : minutes;
  saved.value = false;
}

function onTargetInput(field: keyof TargetDraft, event: Event): void {
  const raw = (event.target as HTMLInputElement).value;
  targets.value[field] = raw === '' ? null : Number(raw);
  saved.value = false;
}

function onBandValueInput(band: BandDraft, event: Event): void {
  band.value = Number((event.target as HTMLInputElement).value);
  saved.value = false;
}

function validate(): string | null {
  for (const band of bands.value) {
    if (band.start_minute >= band.end_minute) {
      return `${days[band.day]?.label ?? 'Day'}: a band must end after it starts.`;
    }
    if (band.kind === 'humidity' && (band.value < 0 || band.value > 100)) {
      return 'Humidity must be between 0 and 100.';
    }
  }

  for (const day of days) {
    for (const kind of kinds) {
      const ordered = bandsFor(day.value, kind.value);
      for (let index = 1; index < ordered.length; index += 1) {
        if (ordered[index]!.start_minute < ordered[index - 1]!.end_minute) {
          return `${day.label}: ${kind.label.toLowerCase()} bands overlap.`;
        }
      }
    }
  }

  return null;
}

async function loadSchedule(): Promise<void> {
  loading.value = true;
  loaded.value = false;
  error.value = null;
  try {
    const { data, error: requestError } = await EnvironmentScheduleService.getEnvironmentSchedule({
      path: { environmentProfileId: props.profileId },
    });
    if (requestError) throw requestError;
    if (!data) return;

    targets.value = {
      target_temperature: data.targets.target_temperature ?? null,
      target_humidity: data.targets.target_humidity ?? null,
    };
    bands.value = data.bands.map((band: EnvironmentTargetPublic) => ({
      key: keyFor(),
      id: band.id,
      day: band.day,
      start_minute: band.start_minute,
      end_minute: band.end_minute,
      kind: band.kind as Kind,
      value: band.value,
      tolerance: band.tolerance ?? null,
    }));
    setServerClock(data.active.day, data.active.minute);
    loaded.value = true;
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to load the schedule.');
  } finally {
    loading.value = false;
  }
}

async function saveSchedule(): Promise<void> {
  const problem = validate();
  if (problem) {
    error.value = problem;
    return;
  }

  saving.value = true;
  error.value = null;
  saved.value = false;

  const payload: EnvironmentScheduleUpdate = {
    targets: {
      target_temperature: targets.value.target_temperature,
      temperature_tolerance: defaults.value.temperature_tolerance,
      target_humidity: targets.value.target_humidity,
      humidity_tolerance: defaults.value.humidity_tolerance,
    },
    bands: bands.value.map((band) => ({
      day: band.day,
      start_minute: band.start_minute,
      end_minute: band.end_minute,
      kind: band.kind,
      value: band.value,
      tolerance: band.tolerance ?? null,
    })),
  };

  try {
    const { data, error: requestError } = await EnvironmentScheduleService.updateEnvironmentSchedule({
      path: { environmentProfileId: props.profileId },
      body: payload,
    });
    if (requestError) throw requestError;
    if (data) {
      bands.value = data.bands.map((band: EnvironmentTargetPublic) => ({
        key: keyFor(),
        id: band.id,
        day: band.day,
        start_minute: band.start_minute,
        end_minute: band.end_minute,
        kind: band.kind as Kind,
        value: band.value,
        tolerance: band.tolerance ?? null,
      }));
      setServerClock(data.active.day, data.active.minute);
    }
    saved.value = true;
    emit('saved');
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to save the schedule.');
  } finally {
    saving.value = false;
  }
}

const hasBands = computed(() => bands.value.length > 0);

function deviation(
  reading: number | null | undefined,
  target: number | null,
  tolerance: number | null,
): { text: string; outside: boolean } | null {
  if (reading == null || target == null || tolerance == null) return null;
  const difference = reading - target;
  const magnitude = Math.abs(difference).toFixed(1);
  if (Math.abs(difference) <= tolerance) {
    return { text: `${reading.toFixed(1)} — within ±${tolerance}`, outside: false };
  }
  return {
    text: `${reading.toFixed(1)} — ${magnitude} ${difference > 0 ? 'above' : 'below'} target`,
    outside: true,
  };
}

const nowDay = ref<number | null>(null);
const nowMinute = ref(0);
let nowTimer: number | undefined;
let clockBaseMs = 0;
let clockBaseDay = 0;
let clockBaseMinute = 0;

function refreshNow(): void {
  if (clockBaseMs === 0) return;

  const elapsedMinutes = Math.floor((Date.now() - clockBaseMs) / 60_000);
  const total = clockBaseMinute + elapsedMinutes;
  nowDay.value = (clockBaseDay + Math.floor(total / MINUTES_PER_DAY)) % 7;
  nowMinute.value = ((total % MINUTES_PER_DAY) + MINUTES_PER_DAY) % MINUTES_PER_DAY;
}

function setServerClock(day: number, minute: number): void {
  clockBaseMs = Date.now();
  clockBaseDay = day;
  clockBaseMinute = minute;
  refreshNow();
}

function activeBand(kind: Kind): BandDraft | undefined {
  if (nowDay.value === null) return undefined;

  return bands.value.find(
    (band) =>
      band.day === nowDay.value &&
      band.kind === kind &&
      band.start_minute <= nowMinute.value &&
      nowMinute.value < band.end_minute,
  );
}

const activeTemperature = computed(() => {
  const band = activeBand('temperature');
  return {
    target: band?.value ?? targets.value.target_temperature,
    tolerance: defaults.value.temperature_tolerance,
  };
});

const activeHumidity = computed(() => {
  const band = activeBand('humidity');
  return {
    target: band?.value ?? targets.value.target_humidity,
    tolerance: defaults.value.humidity_tolerance,
  };
});

const temperatureDeviation = computed(() =>
  deviation(props.temperature, activeTemperature.value.target, activeTemperature.value.tolerance),
);

const humidityDeviation = computed(() =>
  deviation(props.humidity, activeHumidity.value.target, activeHumidity.value.tolerance),
);

onMounted(() => {
  loadSchedule();
  nowTimer = window.setInterval(refreshNow, 30_000);
});

onBeforeUnmount(() => {
  if (nowTimer !== undefined) window.clearInterval(nowTimer);
});
</script>

<template>
  <section class="space-y-4 rounded-lg border border-gray-200 bg-white p-4 shadow-sm dark:border-gray-800 dark:bg-gray-900">
    <div class="flex flex-wrap items-baseline justify-between gap-2">
      <h2 class="text-lg font-semibold text-gray-900 dark:text-gray-100">Light schedule</h2>
      <span
        v-if="saved"
        class="text-xs font-medium text-emerald-700 dark:text-emerald-400"
      >
        Saved
      </span>
    </div>

    <p v-if="loading" class="text-sm text-gray-500 dark:text-gray-400">Loading schedule…</p>
    <p v-else-if="error" class="text-sm text-red-700 dark:text-red-300">{{ error }}</p>

    <template v-if="!loading && loaded">
      <div class="grid gap-3 sm:grid-cols-2">
        <label class="text-sm font-medium text-gray-700 dark:text-gray-200">
          Target temp (°C) ±{{ defaults.temperature_tolerance }}
          <input
            type="number"
            step="0.5"
            class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 text-sm dark:border-gray-700 dark:bg-gray-800"
            :value="targets.target_temperature ?? ''"
            @input="onTargetInput('target_temperature', $event)"
          />
        </label>
        <label class="text-sm font-medium text-gray-700 dark:text-gray-200">
          Target humidity (%) ±{{ defaults.humidity_tolerance }}
          <input
            type="number"
            step="1"
            min="0"
            max="100"
            class="mt-1 w-full rounded-md border border-gray-300 bg-white px-2 py-1 text-sm dark:border-gray-700 dark:bg-gray-800"
            :value="targets.target_humidity ?? ''"
            @input="onTargetInput('target_humidity', $event)"
          />
        </label>
      </div>

      <div
        v-if="temperatureDeviation || humidityDeviation"
        class="flex flex-wrap gap-x-6 gap-y-1 text-xs"
      >
        <span
          v-if="temperatureDeviation"
          :class="temperatureDeviation.outside ? 'text-red-700 dark:text-red-400' : 'text-gray-500 dark:text-gray-400'"
        >
          Temperature: {{ temperatureDeviation.text }}
        </span>
        <span
          v-if="humidityDeviation"
          :class="humidityDeviation.outside ? 'text-red-700 dark:text-red-400' : 'text-gray-500 dark:text-gray-400'"
        >
          Humidity: {{ humidityDeviation.text }}
        </span>
      </div>

      <div class="space-y-3 rounded-md border border-gray-200 p-3 dark:border-gray-800">
        <div class="flex items-center gap-2 text-[11px] text-gray-500 dark:text-gray-400">
          <div class="w-14 shrink-0"></div>
          <div class="min-w-0 flex-1">
            <div class="flex items-center gap-2">
              <div class="w-14 shrink-0"></div>
              <div class="relative h-4 flex-1">
                <span
                  v-for="tick in ticks"
                  :key="tick"
                  class="absolute whitespace-nowrap"
                  :style="{
                    left: `${(tick / MINUTES_PER_DAY) * 100}%`,
                    transform:
                      tick === 0
                        ? 'translateX(0)'
                        : tick === MINUTES_PER_DAY
                          ? 'translateX(-100%)'
                          : 'translateX(-50%)',
                  }"
                >
                  {{ tickLabel(tick) }}
                </span>
              </div>
            </div>
          </div>
        </div>

        <div v-for="day in days" :key="day.value" class="space-y-1">
          <div class="flex gap-2">
            <button
              type="button"
              class="w-14 shrink-0 pt-1 text-left text-xs font-semibold text-gray-700 hover:text-emerald-700 dark:text-gray-300 dark:hover:text-emerald-400"
              :aria-label="`Copy ${day.label} to other days`"
              :title="`Copy ${day.label} to other days`"
              @click="openCopyDay(day.value)"
            >
              {{ day.short }}
            </button>
            <div class="relative min-w-0 flex-1 space-y-1">
              <div v-for="kind in kinds" :key="kind.value" class="flex items-center gap-2">
                <div class="w-14 shrink-0 text-[10px] uppercase tracking-wide text-gray-400 dark:text-gray-500">
                  {{ kind.label }}
                </div>
                <button
                  type="button"
                  data-band-track
                  class="relative h-5 min-w-0 flex-1 touch-none overflow-hidden rounded bg-gray-100 text-left select-none dark:bg-gray-800"
                  :aria-label="`Add ${kind.label.toLowerCase()} band on ${day.label}`"
                  @click="addBandAt(day.value, kind.value, $event)"
                >
                  <span
                    v-for="band in bandsFor(day.value, kind.value)"
                    :key="band.key"
                    class="group absolute inset-y-0 cursor-grab touch-none rounded-sm border-l border-r active:cursor-grabbing"
                    :class="kindColor(band.kind)"
                    :style="bandStyle(band)"
                    :title="`${minutesToTime(band.start_minute)}–${minutesToTime(band.end_minute)}`"
                    @pointerdown.stop="startBandDrag(band, 'move', $event)"
                    @click.stop="onBarClick(band)"
                  >
                    <span
                      class="absolute inset-y-0 right-0 w-2 cursor-ew-resize bg-black/20 opacity-0 group-hover:opacity-100"
                      @pointerdown.stop.prevent="startBandDrag(band, 'resize-end', $event)"
                      @click.stop
                    ></span>
                  </span>
                </button>
              </div>

              <div
                v-if="day.value === nowDay"
                class="pointer-events-none absolute inset-y-0 right-0 z-10"
                style="left: calc(3.5rem + 0.5rem)"
              >
                <div
                  class="absolute inset-y-0 w-0.5 -translate-x-1/2 bg-rose-500/80"
                  :style="{ left: `${(nowMinute / MINUTES_PER_DAY) * 100}%` }"
                  :title="`Now ${minutesToTime(nowMinute)}`"
                ></div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div class="flex flex-wrap items-center gap-3">
        <button
          type="button"
          class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
          :disabled="saving"
          @click="saveSchedule"
        >
          {{ saving ? 'Saving…' : 'Save schedule' }}
        </button>
        <span v-if="!hasBands" class="text-xs text-gray-500 dark:text-gray-400">
          No bands yet. Click a lane to add one.
        </span>
      </div>
    </template>
  </section>

  <div
    v-if="copySourceDay !== null"
    class="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
    role="dialog"
    aria-modal="true"
    aria-labelledby="copy-day-dialog-title"
    @click.self="closeCopyDay"
  >
    <div class="w-full max-w-sm rounded-lg bg-white p-4 shadow-xl dark:bg-gray-900">
      <div class="flex items-center justify-between gap-3">
        <h3 id="copy-day-dialog-title" class="text-base font-semibold text-gray-900 dark:text-gray-100">
          Copy {{ copySourceLabel }} to other days
        </h3>
        <button
          type="button"
          class="rounded p-1 text-gray-500 hover:bg-gray-100 dark:text-gray-400 dark:hover:bg-gray-800"
          aria-label="Close"
          @click="closeCopyDay"
        >
          ✕
        </button>
      </div>

      <p class="mt-2 text-xs text-gray-500 dark:text-gray-400">
        This replaces all light, temperature, and humidity bands on the selected days.
      </p>

      <div class="mt-3 grid grid-cols-2 gap-2">
        <label
          v-for="day in copyCandidates"
          :key="day.value"
          class="flex items-center gap-2 text-sm text-gray-700 dark:text-gray-200"
        >
          <input
            v-model="copyTargets"
            type="checkbox"
            :value="day.value"
            class="size-4 rounded border-gray-300 text-emerald-600 focus:ring-emerald-500 dark:border-gray-700 dark:bg-gray-800"
          />
          {{ day.label }}
        </label>
      </div>

      <button
        type="button"
        class="mt-3 text-xs font-medium text-emerald-700 hover:underline dark:text-emerald-400"
        @click="toggleAllCopyDays"
      >
        {{ allCopySelected ? 'Clear all' : 'Select all' }}
      </button>

      <div class="mt-4 flex items-center justify-between">
        <button
          type="button"
          class="text-sm font-medium text-gray-600 hover:underline dark:text-gray-300"
          @click="closeCopyDay"
        >
          Cancel
        </button>
        <button
          type="button"
          class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
          :disabled="copyTargets.length === 0"
          @click="applyDayToSelected"
        >
          Apply
        </button>
      </div>
    </div>
  </div>

  <div
    v-if="editingBand"
    class="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
    role="dialog"
    aria-modal="true"
    aria-labelledby="band-dialog-title"
    @click.self="closeBand"
  >
    <div class="w-full max-w-sm rounded-lg bg-white p-4 shadow-xl dark:bg-gray-900">
      <div class="flex items-center justify-between gap-3">
        <h3 id="band-dialog-title" class="text-base font-semibold text-gray-900 dark:text-gray-100">
          {{ editingDay }} · {{ editingKind }}
        </h3>
        <button
          type="button"
          class="rounded p-1 text-gray-500 hover:bg-gray-100 dark:text-gray-400 dark:hover:bg-gray-800"
          aria-label="Close"
          @click="closeBand"
        >
          ✕
        </button>
      </div>

      <div class="mt-4 space-y-3 text-sm">
        <label class="block font-medium text-gray-700 dark:text-gray-200">
          Start
          <input
            type="time"
            step="60"
            class="mt-1 block w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
            :value="minutesToTime(editingBand.start_minute)"
            @input="onTimeInput(editingBand, 'start_minute', $event)"
          />
        </label>

        <label class="block font-medium text-gray-700 dark:text-gray-200">
          End
          <input
            type="time"
            step="60"
            class="mt-1 block w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
            :value="endTimeValue(editingBand)"
            @input="onEndTimeInput(editingBand, $event)"
          />
        </label>

        <label
          v-if="editingBand.kind !== 'light'"
          class="block font-medium text-gray-700 dark:text-gray-200"
        >
          Value
          <input
            type="number"
            :step="editingBand.kind === 'humidity' ? 1 : 0.5"
            class="mt-1 block w-full rounded-md border border-gray-300 bg-white px-2 py-1 dark:border-gray-700 dark:bg-gray-800"
            :value="editingBand.value"
            @input="onBandValueInput(editingBand, $event)"
          />
        </label>
      </div>

      <div class="mt-5 flex items-center justify-between">
        <button
          type="button"
          class="text-sm font-medium text-red-600 hover:underline dark:text-red-400"
          @click="deleteEditingBand"
        >
          Delete
        </button>
        <button
          type="button"
          class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700"
          @click="closeBand"
        >
          Done
        </button>
      </div>
    </div>
  </div>
</template>
