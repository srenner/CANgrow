<script setup lang="ts">
    import { useRoute } from 'vue-router';
    import { ref, onMounted, onBeforeUnmount, computed } from 'vue'
    import { type EnvironmentHistoryPublic, type EnvironmentProfilePublic, type EnvironmentPublic, type ActiveTargets } from '@/api/types.gen';
    import {    Environment as EnvironmentService, 
                EnvironmentProfile as EnvironmentProfileService,
                EnvironmentSchedule as EnvironmentScheduleService,
                Live as LiveService } from '@/api/sdk.gen';
    import EnvironmentHistorySnapshot from '@/components/EnvironmentHistorySnapshot.vue';
    import LiveChart, { type LiveChartSeries } from '@/components/LiveChart.vue';
    import type { TimeRegion } from '@/components/charts/timeRegionsPlugin';
    import { useLiveCache } from '@/composables/useLiveCache';
    import { apiErrorMessage } from '@/util/apiError';
    import type { AlignedData } from 'uplot';

    const route = useRoute()
    const id = computed(() => parseInt(route.params.id as string))

    const environment = ref<EnvironmentPublic>();
    const environmentProfile = ref<EnvironmentProfilePublic>();
    const environmentHistoryLatest = ref<EnvironmentHistoryPublic>();
    const loading = ref(false);
    const error = ref<string | null>(null);
    const profiles = ref<EnvironmentProfilePublic[]>([]);
    const selectedProfileId = ref<number | null>(null);
    const assignmentOpen = ref(false);
    const assigningProfile = ref(false);
    const profileError = ref<string | null>(null);
    const activeTargets = ref<ActiveTargets | null>(null);

    const liveTemps = useLiveCache<EnvironmentHistoryPublic>(
        (t) => t.temperature!,
        (t) => t.datetime,
        15 * 60 * 1000 // matches the API live cache window
    )

    const liveChartData = computed<AlignedData>(() => {
        const timestamps: number[] = liveTemps.items.value.map((t) => t.datetime);
        const temps: (number | null)[] = liveTemps.items.value.map((t) => t.temperature ?? null);
        const humidities: (number | null)[] = liveTemps.items.value.map((t) => t.humidity ?? null);
        return [timestamps, temps, humidities];
    });

    const liveChartSeries: LiveChartSeries[] = [
        { label: 'Temperature', unit: '°C', axis: 'left' },
        { label: 'Humidity', unit: '%', colorVar: '--chart-line-2', axis: 'right' },
    ];

    /** Very translucent slices marking when a relay was on. */
    const LIGHT_BAND_COLOR = 'rgba(251, 191, 36, 0.24)';
    const HEAT_BAND_COLOR = 'rgba(239, 68, 68, 0.14)';

    type RelayState = 'light' | 'heat' | 'both';

    function relayState(record: EnvironmentHistoryPublic): RelayState | null {
        if (record.light_status && record.heat_status) return 'both';
        if (record.light_status) return 'light';
        if (record.heat_status) return 'heat';
        return null;
    }

    function relayStyle(state: RelayState): Pick<TimeRegion, 'color' | 'stripeColor'> {
        if (state === 'both') {
            // Diagonally striped instead of compositing yellow + red into green.
            return { color: LIGHT_BAND_COLOR, stripeColor: HEAT_BAND_COLOR };
        }
        return { color: state === 'light' ? LIGHT_BAND_COLOR : HEAT_BAND_COLOR };
    }

    /**
     * Collapse consecutive samples into one region per relay state. A sample's
     * state is held until the next sample; the last one spans one extra interval.
     */
    function buildBands(): TimeRegion[] {
        const records = liveTemps.items.value;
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

    const liveBands = computed<TimeRegion[]>(buildBands);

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
                selectedProfileId.value = environment.value.environment_profile_id ?? null;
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

    async function applyProfile() {
        if (!environment.value || assigningProfile.value) return;

        assigningProfile.value = true;
        profileError.value = null;
        try {
            const profileId = selectedProfileId.value;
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
        selectedProfileId.value = environment.value?.environment_profile_id ?? null;
        profileError.value = null;
        assignmentOpen.value = true;
    }

    function closeAssignment() {
        assignmentOpen.value = false;
        profileError.value = null;
    }

    const profileAssignmentChanged = computed(
        () => selectedProfileId.value !== (environment.value?.environment_profile_id ?? null),
    );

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
            <LiveChart :data="liveChartData" :series="liveChartSeries" :bands="liveBands"></LiveChart>
        </div>

        <div
            v-if="assignmentOpen"
            class="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
            role="dialog"
            aria-modal="true"
            aria-labelledby="assign-profile-dialog-title"
            @click.self="closeAssignment"
        >
            <div class="w-full max-w-sm rounded-lg bg-white p-4 shadow-xl dark:bg-gray-900">
                <h3 id="assign-profile-dialog-title" class="text-base font-semibold text-gray-900 dark:text-gray-100">
                    Change profile
                </h3>
                <label for="profile-select" class="mt-3 block text-sm font-medium text-gray-700 dark:text-gray-200">
                    Profile
                    <select
                        id="profile-select"
                        v-model="selectedProfileId"
                        class="mt-1 block w-full rounded-md border border-gray-300 bg-white px-2 py-1 text-sm dark:border-gray-700 dark:bg-gray-800"
                    >
                        <option :value="null">Unmanaged</option>
                        <option v-for="profile in profiles" :key="profile.id" :value="profile.id">
                            {{ profile.name }}
                        </option>
                    </select>
                </label>
                <p v-if="profileError" class="mt-3 text-sm text-red-700 dark:text-red-300">{{ profileError }}</p>
                <div class="mt-4 flex items-center justify-end gap-2">
                    <button
                        type="button"
                        class="text-sm font-medium text-gray-600 hover:underline dark:text-gray-300"
                        @click="closeAssignment"
                    >
                        Cancel
                    </button>
                    <button
                        type="button"
                        class="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
                        :disabled="!profileAssignmentChanged || assigningProfile"
                        @click="applyProfile"
                    >
                        {{ assigningProfile ? 'Assigning…' : 'Apply' }}
                    </button>
                </div>
            </div>
        </div>
    </div>
</template>

<style scoped></style>