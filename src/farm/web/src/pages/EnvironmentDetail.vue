<script setup lang="ts">
    import { useRoute } from 'vue-router';
    import { ref, shallowRef, onMounted, onBeforeUnmount, computed, nextTick } from 'vue'
    import { CheckIcon, PencilIcon, XMarkIcon } from '@heroicons/vue/24/outline';
    import type { CropPublic, EnvironmentHistoryPublic, EnvironmentPublic, EnvironmentStageSchedulePublic, ActiveTargets, NodePublic } from '@/api/types.gen';
    import {    Crop as CropService,
                Environment as EnvironmentService,
                Node as NodeService,
                Live as LiveService } from '@/api/sdk.gen';
    import CanNodeIcon from '@/components/CanNodeIcon.vue';
    import EnvironmentHistorySnapshot from '@/components/EnvironmentHistorySnapshot.vue';
    import LightScheduleBar from '@/components/LightScheduleBar.vue';
    import LiveChart, { type LiveChartSeries } from '@/components/LiveChart.vue';
    import ChartDensitySlider from '@/components/charts/ChartDensitySlider.vue';
    import PrimaryCropDialog from '@/components/PrimaryCropDialog.vue';
    import type { TimeRegion } from '@/components/charts/timeRegionsPlugin';
    import type { ValueBand } from '@/components/charts/valueBandsPlugin';
    import { useLiveCache } from '@/composables/useLiveCache';
    import { useLiveChartData } from '@/composables/useLiveChartData';
    import { useDarkMode } from '@/composables/useDarkMode';
    import { apiErrorMessage } from '@/util/apiError';
    import { lineBandColor } from '@/util/chartColors';
    import { downsampleSeries, ALL_POINTS_BUCKET_MS, DEFAULT_BUCKET_MS, MIN_BUCKET_MS, MAX_BUCKET_MS } from '@/util/downsample';
    import type { AlignedData } from 'uplot';

    const route = useRoute()
    const id = computed(() => parseInt(route.params.id as string))

    const environment = ref<EnvironmentPublic>();
    const node = ref<NodePublic>();
    const environmentHistoryLatest = ref<EnvironmentHistoryPublic>();
    const loading = ref(false);
    const error = ref<string | null>(null);
    const crops = ref<CropPublic[]>([]);
    const activeStageName = ref<string | null>(null);
    const assignmentOpen = ref(false);
    const assigningPrimaryCrop = ref(false);
    const primaryCropError = ref<string | null>(null);
    const editingName = ref(false);
    const nameInput = ref('');
    const savingName = ref(false);
    const renameError = ref<string | null>(null);
    const nameInputEl = ref<HTMLInputElement | null>(null);
    const activeTargets = ref<ActiveTargets | null>(null);
    const activeSchedule = ref<EnvironmentStageSchedulePublic | null>(null);

    const liveTemps = useLiveCache<EnvironmentHistoryPublic>(
        (t) => t.temperature!,
        (t) => t.datetime,
        15 * 60 * 1000 // matches the API live cache window
    )

    function toChartData(records: EnvironmentHistoryPublic[]): AlignedData {
        return [
            records.map((record) => record.datetime),
            records.map((record) => record.temperature ?? null),
            records.map((record) => record.humidity ?? null),
        ] as AlignedData;
    }

    const temperatureChartSeries: LiveChartSeries[] = [
        { label: 'Temperature', unit: '°C', axis: 'left' },
    ];

    const humidityChartSeries: LiveChartSeries[] = [
        { label: 'Humidity', unit: '%', colorVar: '--chart-line-2', axis: 'left' },
    ];

    const { isDark } = useDarkMode();
    function bandColors(): { light: string; heat: string } {
        return isDark.value
            ? { light: 'rgba(251, 191, 36, 0.18)', heat: 'rgba(248, 32, 32, 0.16)' }
            : { light: 'rgba(251, 191, 36, 0.38)', heat: 'rgba(239, 68, 68, 0.26)' };
    }



    type Relay = 'light' | 'heat';

    const RELAY_STRIP_PX = 14; // height per strip
    const RELAY_ROW_GAP_PX = 2;

    const RELAY_ROWS: { relay: Relay; topOffsetPx: number }[] = [
        { relay: 'light', topOffsetPx: 0 },
        { relay: 'heat', topOffsetPx: RELAY_STRIP_PX + RELAY_ROW_GAP_PX },
    ];

    function relayColor(relay: Relay): string {
        return bandColors()[relay];
    }
    /** Merge adjacent active relay samples into continuous time bands. */
    function buildBands(records: EnvironmentHistoryPublic[]): TimeRegion[] {
        const bands: TimeRegion[] = [];

        for (const row of RELAY_ROWS) {
            let run: { start: number; end: number } | null = null;

            function flush() {
                if (!run) return;
                bands.push({
                    start: run.start,
                    end: run.end,
                    topStripPx: RELAY_STRIP_PX,
                    topOffsetPx: row.topOffsetPx,
                    color: relayColor(row.relay),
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

    const liveBands = shallowRef<TimeRegion[]>([]);

    const {
        plotDetail,
        bucketLabel,
        chartData,
        xRange,
        bucketMin,
        bucketMax,
        bucketStep,
    } = useLiveChartData<EnvironmentHistoryPublic>({
        records: liveTemps.items,
        getTime: (record) => record.datetime,
        toAlignedData: toChartData,
        downsample: downsampleSeries,
        density: {
            min: ALL_POINTS_BUCKET_MS,
            max: MAX_BUCKET_MS,
            step: MIN_BUCKET_MS,
            default: DEFAULT_BUCKET_MS,
        },
        onRebuild: (records) => {
            liveBands.value = buildBands(records);
        },
    });

    const temperatureChartData = computed<AlignedData>(() => {
        const [x, temperature] = chartData.value;
        return [x ?? [], temperature ?? []] as AlignedData;
    });

    const humidityChartData = computed<AlignedData>(() => {
        const [x, , humidity] = chartData.value;
        return [x ?? [], humidity ?? []] as AlignedData;
    });

    let socket: WebSocket | null = null;
    let scheduleTargetsTimer: number | undefined;

    onMounted(() => {
        loadEnvironment();
        scheduleTargetsTimer = window.setInterval(loadScheduleTargets, 60_000);
        socket = new WebSocket('ws://localhost:8000/live/ws/environment-history/' + id.value);
        socket.onmessage = (event) => {
            const msgObject = JSON.parse(event.data);
            environmentHistoryLatest.value = msgObject;
            liveTemps.add(msgObject);
        };
        socket.onerror = (error) => {
            console.error('WebSocket error:', error);
        };
    });

    onBeforeUnmount(() => {
        if (scheduleTargetsTimer !== undefined) window.clearInterval(scheduleTargetsTimer);
        socket?.close();
        socket = null;
    });

    async function loadEnvironment() {
        loading.value = true;
        error.value = null;
        try {
            const { data, error: requestError } = await EnvironmentService.getEnvironment({ path: { id: id.value } });
            if (requestError) throw requestError;
            environment.value = data;
        }
        catch (err) {
            error.value = apiErrorMessage(err, 'Error loading environment ' + id.value);
        }
        finally {
            loading.value = false;
            if (environment.value) {
                await loadNode();
                await loadCrops();
                await loadScheduleTargets();
                // Live history is keyed by environment id.
                await loadHistoryCacheFromServer();
            }
        }
    }

    async function loadNode() {
        node.value = undefined;
        const nodeId = environment.value?.node_id;
        if (nodeId == null) return;
        try {
            const { data, error: requestError } = await NodeService.getNode({ path: { id: nodeId } });
            if (requestError) throw requestError;
            node.value = data ?? undefined;
        }
        catch (err) {
            console.error(err);
        }
    }

    async function loadCrops() {
        try {
            const { data, error: requestError } = await CropService.listCrops();
            if (requestError) throw requestError;
            crops.value = data ?? [];
        }
        catch (err) {
            console.error(err);
        }
    }

    const environmentCrops = computed(() =>
        crops.value.filter((crop) => crop.environment_id === environment.value?.id),
    );

    async function loadScheduleTargets() {
        try {
            const { data, error: requestError } = await EnvironmentService.getEnvironmentActiveSchedule({
                path: { id: id.value },
            });
            if (requestError) throw requestError;
            activeSchedule.value = data ?? null;
            activeTargets.value = data?.active ?? null;
            activeStageName.value = data?.stage_name ?? null;
        }
        catch {
            activeSchedule.value = null;
            activeTargets.value = null;
            activeStageName.value = null;
        }
    }

    async function applyPrimaryCrop(cropId: number | null) {
        if (!environment.value || assigningPrimaryCrop.value) return;

        assigningPrimaryCrop.value = true;
        primaryCropError.value = null;
        try {
            const { data, error: requestError } = await EnvironmentService.updateEnvironment({
                path: { id: environment.value.id },
                body: { primary_crop_id: cropId },
            });
            if (requestError) throw requestError;

            environment.value = data ?? {
                ...environment.value,
                primary_crop_id: cropId,
            };
            await loadScheduleTargets();
            assignmentOpen.value = false;
        }
        catch (err) {
            primaryCropError.value = apiErrorMessage(err, 'Unable to assign the primary crop.');
        }
        finally {
            assigningPrimaryCrop.value = false;
        }
    }

    function openAssignment() {
        primaryCropError.value = null;
        assignmentOpen.value = true;
    }

    function closeAssignment() {
        assignmentOpen.value = false;
        primaryCropError.value = null;
    }

    function startRename() {
        if (!environment.value) return;
        nameInput.value = environment.value.name;
        renameError.value = null;
        editingName.value = true;
        void nextTick(() => {
            nameInputEl.value?.focus();
            nameInputEl.value?.select();
        });
    }

    function cancelRename() {
        editingName.value = false;
        renameError.value = null;
    }

    async function saveRename() {
        if (!environment.value || savingName.value) return;
        const defaultName = node.value?.name || node.value?.hardware_uid || environment.value.name;
        const name = nameInput.value.trim() || defaultName;
        savingName.value = true;
        renameError.value = null;
        try {
            const { data, error: requestError } = await EnvironmentService.updateEnvironment({
                path: { id: environment.value.id },
                body: { name },
            });
            if (requestError) throw requestError;
            environment.value = data ?? { ...environment.value, name };
            editingName.value = false;
        }
        catch (err) {
            renameError.value = apiErrorMessage(err, 'Unable to rename the environment.');
        }
        finally {
            savingName.value = false;
        }
    }

    const nodeStatus = computed(() => {
        if (environment.value?.node_id == null) return null;
        return node.value?.status;
    });

    const currentCropLabel = computed(() => {
        if (!environment.value) return '';
        if (environment.value.primary_crop_id == null) return 'Unmanaged';
        const cropName =
            crops.value.find((crop) => crop.id === environment.value?.primary_crop_id)?.name ??
            `Crop ${environment.value.primary_crop_id}`;
        return activeStageName.value ? `${cropName} · ${activeStageName.value}` : cropName;
    });

    function expectedRange(
        target: number | null | undefined,
        tolerance: number | null | undefined,
    ): { min: number; max: number } | null {
        if (target == null || tolerance == null) return null;
        return { min: target - tolerance, max: target + tolerance };
    }

    const temperatureRange = computed(() =>
        expectedRange(activeTargets.value?.target_temperature, activeTargets.value?.temperature_tolerance),
    );

    const humidityRange = computed(() =>
        expectedRange(activeTargets.value?.target_humidity, activeTargets.value?.humidity_tolerance),
    );

    const temperatureValueBands = computed<ValueBand[]>(() =>
        temperatureRange.value
            ? [{ ...temperatureRange.value, color: lineBandColor('--chart-line', isDark.value), padding: 2 }]
            : [],
    );

    const humidityValueBands = computed<ValueBand[]>(() =>
        humidityRange.value
            ? [{ ...humidityRange.value, color: lineBandColor('--chart-line-2', isDark.value), padding: 2 }]
            : [],
    );

    const lightBands = computed(() =>
        (activeSchedule.value?.bands ?? []).filter((band) => band.kind === 'light'),
    );

    const showAllLightDays = ref(false);

    const lightBandsByDay = computed(() =>
        dayLabels.map((_, day) => ({
            day,
            bands: lightBands.value.filter((band) => band.day === day),
        })),
    );

    const visibleLightBandsByDay = computed(() => {
        if (showAllLightDays.value || !activeTargets.value) return lightBandsByDay.value;
        return lightBandsByDay.value.filter((row) => row.day === activeTargets.value?.day);
    });

    const dayLabels = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

    function dayLabel(day: number): string {
        return dayLabels[day] ?? `Day ${day}`;
    }

    async function loadHistoryCacheFromServer() {
        try {
            const { data } = await LiveService.getLiveEnvironmentHistoryByGroupLiveEnvironmentHistoryEnvironmentIdGet({
                path: { environmentId: id.value }
            });
            if(data && data.length > 0) {
                environmentHistoryLatest.value = data[data.length - 1];
                data.forEach((record) => liveTemps.add(record));
            }
        }
        catch (err) {
            console.error(err);
        }
    }

</script>

<template>
    <div class="mx-auto w-full max-w-5xl space-y-4 px-4 py-6">
        <div class="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
            <h1 class="flex min-w-0 flex-wrap items-center gap-x-2">
                <CanNodeIcon :status="nodeStatus" :last-seen-at="node?.last_seen_at" />
                <form
                    v-if="editingName"
                    class="flex min-w-0 items-center gap-1"
                    @submit.prevent="saveRename"
                >
                    <input
                        ref="nameInputEl"
                        v-model="nameInput"
                        type="text"
                        aria-label="Environment name"
                        :disabled="savingName"
                        class="min-w-0 rounded-md border border-gray-300 bg-white px-2 py-1 text-base font-semibold text-gray-900 focus:border-emerald-500 focus:outline-none disabled:opacity-60 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-100"
                        @keydown.esc.prevent="cancelRename"
                    />
                    <button
                        type="submit"
                        class="btn btn-ghost btn-xs btn-square text-emerald-700 dark:text-emerald-400"
                        title="Save name"
                        aria-label="Save name"
                        :disabled="savingName"
                    >
                        <CheckIcon class="size-4" />
                    </button>
                    <button
                        type="button"
                        class="btn btn-ghost btn-xs btn-square text-gray-600 dark:text-gray-300"
                        title="Cancel rename"
                        aria-label="Cancel rename"
                        :disabled="savingName"
                        @click="cancelRename"
                    >
                        <XMarkIcon class="size-4" />
                    </button>
                </form>
                <template v-else>
                    <span class="text-xl font-semibold">{{ environment?.name }}</span>
                    <button
                        v-if="environment"
                        type="button"
                        class="btn btn-ghost btn-xs btn-square text-gray-500 dark:text-gray-400"
                        title="Rename environment"
                        aria-label="Rename environment"
                        @click="startRename"
                    >
                        <PencilIcon class="size-4" />
                    </button>
                </template>
                <span v-if="environment?.descr" class="text-sm font-normal text-gray-500 dark:text-gray-400">
                    — {{ environment.descr }}
                </span>
            </h1>
            <div class="flex items-center gap-2 text-sm text-gray-700 dark:text-gray-300">
                <span>{{ currentCropLabel }}</span>
                <button
                    type="button"
                    class="font-medium text-emerald-700 hover:underline dark:text-emerald-400"
                    @click="openAssignment"
                >
                    Change
                </button>
            </div>
        </div>
        <p v-if="renameError" class="text-sm text-red-700 dark:text-red-300">{{ renameError }}</p>
        <div v-if="loading">Loading...</div>
        <div v-else-if="error">{{ error }}</div>
        <div v-else class="space-y-4">
            <p v-if="primaryCropError" class="text-sm text-red-700 dark:text-red-300">{{ primaryCropError }}</p>

            <div>
                <EnvironmentHistorySnapshot
                    :record="environmentHistoryLatest"
                    :temperature-range="temperatureRange"
                    :humidity-range="humidityRange"
                />
            </div>

            <section
                v-if="activeSchedule?.stage_name"
                class="rounded-lg border border-gray-200 bg-white p-4 shadow-sm dark:border-gray-800 dark:bg-gray-900"
            >
                <div class="flex flex-wrap items-baseline justify-between gap-2">
                    <h2 class="text-sm font-semibold text-gray-900 dark:text-gray-100">
                        {{ activeSchedule.stage_name }}
                    </h2>
                </div>
                <p v-if="!lightBands.length" class="mt-2 text-xs text-gray-500 dark:text-gray-400">
                    No light bands scheduled.
                </p>
                <div v-else class="mt-3 space-y-1.5">
                    <LightScheduleBar
                        v-for="(row, index) in visibleLightBandsByDay"
                        :key="row.day"
                        :day-label="dayLabel(row.day)"
                        :bands="row.bands"
                        :now-minute="activeTargets?.day === row.day ? activeTargets.minute : null"
                        :show-axis="index === 0"
                        :label="`${dayLabels[row.day]} light schedule`"
                    />
                    <button
                        type="button"
                        class="flex items-center gap-1 text-xs font-medium text-emerald-700 hover:underline dark:text-emerald-400"
                        :aria-expanded="showAllLightDays"
                        @click="showAllLightDays = !showAllLightDays"
                    >
                        <span
                            class="inline-block transition-transform"
                            :class="showAllLightDays ? 'rotate-90' : ''"
                            aria-hidden="true"
                        >▸</span>
                        {{ showAllLightDays ? 'Show today only' : 'Show all days' }}
                    </button>
                </div>
            </section>
            <div class="space-y-4">
                <div class="space-y-1">
                    <h2 class="text-sm font-semibold text-gray-900 dark:text-gray-100">
                        Live Temperature
                    </h2>
                    <LiveChart
                        :data="temperatureChartData"
                        :series="temperatureChartSeries"
                        :bands="liveBands"
                        :value-bands="temperatureValueBands"
                        :x-range="xRange"
                        :max-height="200"
                    ></LiveChart>
                </div>
                <div class="space-y-1">
                    <h2 class="text-sm font-semibold text-gray-900 dark:text-gray-100">
                        Live Humidity
                    </h2>
                    <LiveChart
                        :data="humidityChartData"
                        :series="humidityChartSeries"
                        :value-bands="humidityValueBands"
                        :x-range="xRange"
                        :max-height="200"
                    ></LiveChart>
                </div>
                <ChartDensitySlider
                    v-model="plotDetail"
                    :min="bucketMin"
                    :max="bucketMax"
                    :step="bucketStep"
                    :label="bucketLabel"
                />
            </div>
        </div>

        <PrimaryCropDialog
            :open="assignmentOpen"
            :crops="environmentCrops"
            :current-crop-id="environment?.primary_crop_id ?? null"
            :saving="assigningPrimaryCrop"
            :error="primaryCropError"
            @close="closeAssignment"
            @apply="applyPrimaryCrop"
        />
    </div>
</template>

<style scoped></style>