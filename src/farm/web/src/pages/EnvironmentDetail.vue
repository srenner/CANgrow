<script setup lang="ts">
    import { useRoute } from 'vue-router';
    import { ref, onMounted, onBeforeUnmount, computed } from 'vue'
    import { type EnvironmentHistoryPublic, type EnvironmentProfilePublic, type EnvironmentPublic } from '@/api/types.gen';
    import {    Environment as EnvironmentService, 
                EnvironmentProfile as EnvironmentProfileService,
                Live as LiveService } from '@/api/sdk.gen';
    import EnvironmentHistorySnapshot from '@/components/EnvironmentHistorySnapshot.vue';
    import LiveChart from '@/components/LiveChart.vue';
    import type { TimeRegion } from '@/components/charts/timeRegionsPlugin';
    import { useLiveCache } from '@/composables/useLiveCache';
    import type { AlignedData } from 'uplot';

    const route = useRoute()
    const id = computed(() => parseInt(route.params.id as string))

    const environment = ref<EnvironmentPublic>();
    const environmentProfile = ref<EnvironmentProfilePublic>();
    const environmentHistoryLatest = ref<EnvironmentHistoryPublic>();
    const loading = ref(false);
    const error = ref<string | null>(null);

    const liveTemps = useLiveCache<EnvironmentHistoryPublic>(
        (t) => t.temperature!,
        (t) => t.datetime,
        15 * 60 * 1000 // matches the API live cache window
    )

    const liveTempAlignedData = computed<AlignedData>(() => {
        const timestamps: number[] = liveTemps.items.value.map((t) => t.datetime);
        const temps: (number | null)[] = liveTemps.items.value.map((t) => t.temperature ?? null);
        return [timestamps, temps];
    });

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

    onMounted(() => {
        loadEnvironment();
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
        socket?.close();
        socket = null;
    });

    async function loadEnvironment() {
        loading.value = true;
        error.value = null;
        try {
            const { data } = await EnvironmentService.getEnvironment({ path: { id: id.value } });            
            environment.value = data;
        }
        catch (err) {
            error.value = err instanceof Error ? err.message : 'Error loading environment ' + id.value;
        }
        finally {
            loading.value = false;
            if (environment.value) {
                if (environment.value.environment_profile_id != null) {
                    await loadActiveProfile();
                }
                // Live history is keyed by environment, not profile.
                await loadHistoryCacheFromServer();
            }
        }
    }

    async function loadActiveProfile() {
        const profileId = environment.value?.environment_profile_id;
        if (profileId == null) return;

        try {
            const { data } = await EnvironmentProfileService.getEnvironmentProfile({ path: { id: profileId } });
            environmentProfile.value = data;
        }
        catch (err) {
            console.error(err);
        }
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
        <h1>
            <span><strong>ENVIRONMENT:</strong> {{ environment?.name }}</span>
            <span v-if="environment?.descr">{{ ' - ' + environment.descr }}</span>
        </h1>
        <div v-if="loading">Loading...</div>
        <div v-else-if="error">{{ error }}</div>
        <div v-else class="space-y-4">
            <div>
                <strong>ACTIVE PROFILE:</strong> {{ environmentProfile?.name }} - {{ environmentProfile?.descr }}
            </div>
            <div>
                <EnvironmentHistorySnapshot :record="environmentHistoryLatest" />
            </div>
            <LiveChart :data="liveTempAlignedData" :bands="liveBands" label="Temperature" unit="°C"></LiveChart>
        </div>
    </div>
</template>

<style scoped></style>