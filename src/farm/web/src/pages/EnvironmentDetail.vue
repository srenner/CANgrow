<script setup lang="ts">
    import { useRoute } from 'vue-router';
    import { ref, shallowRef, onMounted, onBeforeUnmount, computed } from 'vue'
    import { type EnvironmentHistoryPublic, type EnvironmentProfilePublic, type EnvironmentPublic, type ActiveTargets, type NodePublic } from '@/api/types.gen';
    import {    Environment as EnvironmentService, 
                EnvironmentProfile as EnvironmentProfileService,
                EnvironmentSchedule as EnvironmentScheduleService,
                Node as NodeService,
                Live as LiveService } from '@/api/sdk.gen';
    import CanNodeIcon from '@/components/CanNodeIcon.vue';
    import EnvironmentHistorySnapshot from '@/components/EnvironmentHistorySnapshot.vue';
    import LiveChart, { type LiveChartSeries } from '@/components/LiveChart.vue';
    import ChartDensitySlider from '@/components/charts/ChartDensitySlider.vue';
    import ProfileAssignmentDialog from '@/components/ProfileAssignmentDialog.vue';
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
                await loadProfiles();
                await loadActiveProfile();
                await loadScheduleTargets();
                // Live history is keyed by environment, not profile.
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

    const nodeStatus = computed(() => {
        if (environment.value?.node_id == null) return null;
        return node.value?.status;
    });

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
            <h1 class="flex min-w-0 flex-wrap items-center gap-x-2">
                <CanNodeIcon :status="nodeStatus" :last-seen-at="node?.last_seen_at" />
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
                <ChartDensitySlider
                    v-model="plotDetail"
                    :min="bucketMin"
                    :max="bucketMax"
                    :step="bucketStep"
                    :label="bucketLabel"
                />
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