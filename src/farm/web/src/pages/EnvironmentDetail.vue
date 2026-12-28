<script setup lang="ts">
    import { useRoute } from 'vue-router';
    import { ref, shallowRef, onMounted, onBeforeUnmount, computed } from 'vue'
    import type { CropPublic, EnvironmentHistoryPublic, EnvironmentPublic, EnvironmentStageSchedulePublic, ActiveTargets, NodePublic } from '@/api/types.gen';
    import {    Crop as CropService,
                Environment as EnvironmentService,
                Node as NodeService,
                Live as LiveService } from '@/api/sdk.gen';
    import CanNodeIcon from '@/components/CanNodeIcon.vue';
    import EnvironmentHistorySnapshot from '@/components/EnvironmentHistorySnapshot.vue';
    import LiveChart, { type LiveChartSeries } from '@/components/LiveChart.vue';
    import ChartDensitySlider from '@/components/charts/ChartDensitySlider.vue';
    import PrimaryCropDialog from '@/components/PrimaryCropDialog.vue';
    import type { TimeRegion } from '@/components/charts/timeRegionsPlugin';
    import { useLiveCache } from '@/composables/useLiveCache';
    import { useLiveChartData } from '@/composables/useLiveChartData';
    import { useDarkMode } from '@/composables/useDarkMode';
    import { apiErrorMessage } from '@/util/apiError';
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

    const liveChartSeries: LiveChartSeries[] = [
        { label: 'Temperature', unit: '°C', axis: 'left' },
        { label: 'Humidity', unit: '%', colorVar: '--chart-line-2', axis: 'right' },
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

    const lightBands = computed(() =>
        (activeSchedule.value?.bands ?? []).filter((band) => band.kind === 'light'),
    );

    const MINUTES_PER_DAY = 24 * 60;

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

    function bandStyle(band: { start_minute: number; end_minute: number }): Record<string, string> {
        return {
            left: `${(band.start_minute / MINUTES_PER_DAY) * 100}%`,
            width: `${((band.end_minute - band.start_minute) / MINUTES_PER_DAY) * 100}%`,
        };
    }

    const dayLabels = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

    function dayLabel(day: number): string {
        return dayLabels[day] ?? `Day ${day}`;
    }

    function minutesToTime(minutes: number): string {
        const hours = Math.floor(minutes / 60);
        const mins = minutes % 60;
        return `${String(hours).padStart(2, '0')}:${String(mins).padStart(2, '0')}`;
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
                <span class="text-xl font-semibold">{{ environment?.name }}</span>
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
                    <div class="flex items-center gap-2 text-[10px] text-gray-500 dark:text-gray-400 tabular-nums">
                        <span class="w-9 shrink-0"></span>
                        <div class="relative h-3 min-w-0 flex-1">
                            <span
                                v-for="hour in [0, 6, 12, 18, 24]"
                                :key="hour"
                                class="absolute whitespace-nowrap"
                                :style="{
                                    left: `${(hour / 24) * 100}%`,
                                    transform:
                                        hour === 0
                                            ? 'translateX(0)'
                                            : hour === 24
                                                ? 'translateX(-100%)'
                                                : 'translateX(-50%)',
                                }"
                            >
                                {{ String(hour).padStart(2, '0') }}:00
                            </span>
                        </div>
                    </div>
                    <div
                        v-for="row in visibleLightBandsByDay"
                        :key="row.day"
                        class="flex items-center gap-2"
                    >
                        <span class="w-9 shrink-0 text-xs font-medium text-gray-900 dark:text-gray-100">
                            {{ dayLabel(row.day) }}
                        </span>
                        <div
                            class="relative h-4 min-w-0 flex-1 overflow-hidden rounded bg-gray-100 dark:bg-gray-800"
                            :aria-label="`${dayLabels[row.day]} light schedule`"
                        >
                            <span
                                v-for="band in row.bands"
                                :key="band.id"
                                class="absolute inset-y-0 rounded-sm border-l border-r border-amber-500 bg-amber-400/80"
                                :style="bandStyle(band)"
                                :title="`${minutesToTime(band.start_minute)}–${minutesToTime(band.end_minute)}`"
                            ></span>
                            <span
                                v-if="activeTargets && activeTargets.day === row.day"
                                class="pointer-events-none absolute inset-y-0 z-10 w-0.5 -translate-x-1/2 bg-rose-500"
                                :style="{ left: `${(activeTargets.minute / MINUTES_PER_DAY) * 100}%` }"
                                :title="`Now ${minutesToTime(activeTargets.minute)}`"
                            ></span>
                        </div>
                    </div>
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
            <div>
                <LiveChart :data="chartData" :series="liveChartSeries" :bands="liveBands" :x-range="xRange"></LiveChart>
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