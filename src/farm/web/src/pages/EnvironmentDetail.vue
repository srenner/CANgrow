<script setup lang="ts">
    import { useRoute } from 'vue-router';
    import { ref, shallowRef, onMounted, onBeforeUnmount, computed, watch } from 'vue'
    import { type EnvironmentHistoryPublic, type EnvironmentProfilePublic, type EnvironmentPublic, type ActiveTargets } from '@/api/types.gen';
    import {    Environment as EnvironmentService, 
                EnvironmentProfile as EnvironmentProfileService,
                EnvironmentSchedule as EnvironmentScheduleService,
                Live as LiveService } from '@/api/sdk.gen';
    import EnvironmentHistorySnapshot from '@/components/EnvironmentHistorySnapshot.vue';
    import LiveChart, { type LiveChartSeries } from '@/components/LiveChart.vue';
    import ProfileAssignmentDialog from '@/components/ProfileAssignmentDialog.vue';
    import type { TimeRegion } from '@/components/charts/timeRegionsPlugin';
    import { useLiveCache } from '@/composables/useLiveCache';
    import { useDarkMode } from '@/composables/useDarkMode';
    import { apiErrorMessage } from '@/util/apiError';
    import { downsampleSeries, ALL_POINTS_BUCKET_MS, DEFAULT_BUCKET_MS, MIN_BUCKET_MS, MAX_BUCKET_MS } from '@/util/downsample';
    import type { AlignedData } from 'uplot';

    const route = useRoute()
    const id = computed(() => parseInt(route.params.id as string))

    const environment = ref<EnvironmentPublic>();
    const environmentProfile = ref<EnvironmentProfilePublic>();
    const environmentHistoryLatest = ref<EnvironmentHistoryPublic>();
    const loading = ref(false);
    const error = ref<string | null>(null);
    const profiles = ref<EnvironmentProfilePublic[]>([]);
    const assignmentOpen = ref(false);
    const assigningProfile = ref(false);
    const profileError = ref<string | null>(null);
    const activeTargets = ref<ActiveTargets | null>(null);

    const liveTemps = useLiveCache<EnvironmentHistoryPublic>(
        (t) => t.temperature!,
        (t) => t.datetime,
        15 * 60 * 1000 // matches the API live cache window
    )

    /** One plotted point per `bucketMs`; 0 plots every firehose sample. */
    const bucketMs = ref(DEFAULT_BUCKET_MS);

    /**
     * Slider runs min→max left→right: least detail (one point per
     * `MAX_BUCKET_MS`) on the left, every sample on the right.
     */
    const plotDetail = computed({
        get: () => MAX_BUCKET_MS - bucketMs.value,
        set: (value: number) => {
            bucketMs.value = MAX_BUCKET_MS - value;
        },
    });

    const chartData = shallowRef<AlignedData>([[], [], []]);
    const liveBands = shallowRef<TimeRegion[]>([]);
    let lastRenderedBucket = -1;

    /** Minimum gap between chart rebuilds while the density slider moves. */
    const REBUILD_THROTTLE_MS = 100;
    let rebuildTimer: number | undefined;
    let pendingForce = false;

    /**
     * Full time extent of the live cache. Kept separate from the downsampled
     * series so changing the plot density never changes the x-axis range.
     */
    const xRange = computed<[number, number] | null>(() => {
        const records = liveTemps.items.value;
        if (records.length === 0) return null;
        return [records[0]!.datetime, records[records.length - 1]!.datetime];
    });

    function bucketLabel(ms: number): string {
        if (ms <= 0) return 'All';
        return ms >= 1000 ? `${ms / 1000} s` : `${ms} ms`;
    }

    function toChartData(records: EnvironmentHistoryPublic[]): AlignedData {
        return [
            records.map((record) => record.datetime),
            records.map((record) => record.temperature ?? null),
            records.map((record) => record.humidity ?? null),
        ] as AlignedData;
    }

    /**
     * Rebuild the plotted series. While `bucketMs > 0` only redraw when the
     * current bucket advances, so uPlot repaints at the chosen density instead
     * of on every firehose sample. `bucketMs === 0` redraws every message.
     */
    function rebuildChartData(force = false) {
        const records = liveTemps.items.value;

        if (bucketMs.value > 0 && !force) {
            const latest = records[records.length - 1];
            const bucket = latest ? Math.floor(latest.datetime / bucketMs.value) : -1;
            if (bucket === lastRenderedBucket) return;
            lastRenderedBucket = bucket;
        }

        const series = downsampleSeries(records, bucketMs.value);
        chartData.value = toChartData(series);
        liveBands.value = buildBands(records);
    }

    /**
     * Coalesce rebuilds to at most one per `REBUILD_THROTTLE_MS`. Dragging the
     * density slider fires an input event per frame; without this each event
     * runs a full downsample plus a uPlot redraw. The trailing timer makes sure
     * the position the slider is released on is always rendered.
     */
    function scheduleRebuild(force = false) {
        pendingForce = pendingForce || force;
        if (rebuildTimer !== undefined) return;

        rebuildTimer = window.setTimeout(() => {
            rebuildTimer = undefined;
            const nextForce = pendingForce;
            pendingForce = false;
            if (nextForce) lastRenderedBucket = -1;
            rebuildChartData(nextForce);
        }, REBUILD_THROTTLE_MS);
    }

    watch(() => liveTemps.items.value, () => scheduleRebuild(), { immediate: true });
    watch(bucketMs, () => scheduleRebuild(true));

    const liveChartSeries: LiveChartSeries[] = [
        { label: 'Temperature', unit: '°C', axis: 'left' },
        { label: 'Humidity', unit: '%', colorVar: '--chart-line-2', axis: 'right' },
    ];

    const { isDark } = useDarkMode();
    function bandColors(): { light: string; heat: string } {
        return isDark.value
            ? { light: 'rgba(251, 191, 36, 0.09)', heat: 'rgba(248, 32, 32, 0.06)' }
            : { light: 'rgba(251, 191, 36, 0.24)', heat: 'rgba(239, 68, 68, 0.14)' };
    }

    type RelayState = 'light' | 'heat' | 'both';

    function relayState(record: EnvironmentHistoryPublic): RelayState | null {
        if (record.light_status && record.heat_status) return 'both';
        if (record.light_status) return 'light';
        if (record.heat_status) return 'heat';
        return null;
    }

    function relayStyle(state: RelayState): Pick<TimeRegion, 'color' | 'stripeColor'> {
        const { light, heat } = bandColors();
        if (state === 'both') {
            // Diagonally striped instead of compositing yellow + red into green.
            return { color: light, stripeColor: heat };
        }
        return { color: state === 'light' ? light : heat };
    }

    /**
     * Collapse consecutive samples into one region per relay state. A sample's
     * state is held until the next sample; the last one spans one extra interval.
     */
    function buildBands(records: EnvironmentHistoryPublic[]): TimeRegion[] {
        const bands: TimeRegion[] = [];
        let run: { start: number; end: number; state: RelayState } | null = null;

        function flush() {
            if (!run) return;
            bands.push({ start: run.start, end: run.end, ...relayStyle(run.state) });
            run = null;
        }

        for (let i = 0; i < records.length; i += 1) {
            const record = records[i]!;
            const state = relayState(record);

            if (state == null) {
                flush();
                continue;
            }

            const next = records[i + 1];
            const previous = records[i - 1];
            const interval = previous ? record.datetime - previous.datetime : 1000;
            const end = next ? next.datetime : record.datetime + Math.max(interval, 1000);

            if (run && run.state === state && run.end === record.datetime) {
                run.end = end;
            } else {
                flush();
                run = { start: record.datetime, end, state };
            }
        }

        flush();
        return bands;
    }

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
        if (rebuildTimer !== undefined) window.clearTimeout(rebuildTimer);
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
                await loadProfiles();
                await loadActiveProfile();
                await loadScheduleTargets();
                // Live history is keyed by environment, not profile.
                await loadHistoryCacheFromServer();
            }
        }
    }

    async function loadProfiles() {
        try {
            const { data, error: requestError } = await EnvironmentProfileService.listEnvironmentProfiles();
            if (requestError) throw requestError;
            profiles.value = data ?? [];
        }
        catch (err) {
            profileError.value = apiErrorMessage(err, 'Unable to load profiles.');
        }
    }

    async function loadActiveProfile() {
        const profileId = environment.value?.environment_profile_id;
        if (profileId == null) {
            environmentProfile.value = undefined;
            return;
        }

        try {
            const { data, error: requestError } = await EnvironmentProfileService.getEnvironmentProfile({ path: { id: profileId } });
            if (requestError) throw requestError;
            environmentProfile.value = data ?? undefined;
        }
        catch (err) {
            profileError.value = apiErrorMessage(err, 'Unable to load the assigned profile.');
        }
    }

    async function loadScheduleTargets() {
        const profileId = environment.value?.environment_profile_id;
        if (profileId == null) {
            activeTargets.value = null;
            return;
        }

        try {
            const { data, error: requestError } = await EnvironmentScheduleService.getEnvironmentSchedule({
                path: { environmentProfileId: profileId },
            });
            if (requestError) throw requestError;
            activeTargets.value = data?.active ?? null;
        }
        catch {
            activeTargets.value = null;
        }
    }

    async function applyProfile(profileId: number | null) {
        if (!environment.value || assigningProfile.value) return;

        assigningProfile.value = true;
        profileError.value = null;
        try {
            const { data, error: requestError } = await EnvironmentService.updateEnvironment({
                path: { id: environment.value.id },
                body: { environment_profile_id: profileId },
            });
            if (requestError) throw requestError;

            environment.value = data ?? {
                ...environment.value,
                environment_profile_id: profileId,
            };
            environmentProfile.value = undefined;
            await loadActiveProfile();
            await loadScheduleTargets();
            assignmentOpen.value = false;
        }
        catch (err) {
            profileError.value = apiErrorMessage(err, 'Unable to assign the profile.');
        }
        finally {
            assigningProfile.value = false;
        }
    }

    function openAssignment() {
        profileError.value = null;
        assignmentOpen.value = true;
    }

    function closeAssignment() {
        assignmentOpen.value = false;
        profileError.value = null;
    }

    const currentProfileLabel = computed(() => {
        if (!environment.value) return '';
        if (environment.value.environment_profile_id == null) return 'Unmanaged';
        return environmentProfile.value?.name ?? 'Loading…';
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
            <h1 class="min-w-0">
                <span class="text-xl font-semibold">{{ environment?.name }}</span>
                <span v-if="environment?.descr" class="text-sm font-normal text-gray-500 dark:text-gray-400">
                    — {{ environment.descr }}
                </span>
            </h1>
            <div class="flex items-center gap-2 text-sm text-gray-700 dark:text-gray-300">
                <span>{{ currentProfileLabel }}</span>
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
            <p v-if="profileError" class="text-sm text-red-700 dark:text-red-300">{{ profileError }}</p>

            <div>
                <EnvironmentHistorySnapshot
                    :record="environmentHistoryLatest"
                    :temperature-range="temperatureRange"
                    :humidity-range="humidityRange"
                />
            </div>
            <div>
                <LiveChart :data="chartData" :series="liveChartSeries" :bands="liveBands" :x-range="xRange"></LiveChart>
                <div class="mt-2 flex items-center justify-end gap-2 text-xs">
                    <label for="plot-density" class="text-gray-500 dark:text-gray-400">
                        {{ bucketLabel(bucketMs) }}
                    </label>
                    <input
                        id="plot-density"
                        v-model.number="plotDetail"
                        type="range"
                        class="h-2 w-40 cursor-pointer accent-emerald-600"
                        :min="ALL_POINTS_BUCKET_MS"
                        :max="MAX_BUCKET_MS"
                        :step="MIN_BUCKET_MS"
                        aria-label="Plot density (time per point)"
                    />
                </div>
            </div>
        </div>

        <ProfileAssignmentDialog
            :open="assignmentOpen"
            :profiles="profiles"
            :current-profile-id="environment?.environment_profile_id ?? null"
            :saving="assigningProfile"
            :error="profileError"
            @close="closeAssignment"
            @apply="applyProfile"
        />
    </div>
</template>

<style scoped></style>