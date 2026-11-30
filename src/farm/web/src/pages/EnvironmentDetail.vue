<script setup lang="ts">
    import { useRoute } from 'vue-router';
    import { ref, onMounted, onBeforeUnmount, computed } from 'vue'
    import { type EnvironmentHistoryPublic, type EnvironmentProfilePublic, type EnvironmentPublic } from '@/api/types.gen';
    import {    Environment as EnvironmentService, 
                EnvironmentProfile as EnvironmentProfileService,
                Live as LiveService } from '@/api/sdk.gen';
    import EnvironmentHistorySnapshot from '@/components/EnvironmentHistorySnapshot.vue';
    import LiveChart from '@/components/LiveChart.vue';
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
        1 * 60 * 1000 // 1min
    )

    const liveTempAlignedData = computed<AlignedData>(() => {
        const timestamps: number[] = liveTemps.items.value.map((t) => t.datetime);
        const temps: number[] = liveTemps.items.value.map((t) => t.temperature ?? NaN);
        return [timestamps, temps];
    });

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

    const opts: uPlot.Options = {
        width: 999,
        height: 300,
        series: [
            {},
            {
                label: "Temp",
                stroke: "red",
            },
        ]
    };

</script>

<template>
    
    <h1>
        <span><strong>ENVIRONMENT:</strong> {{ environment?.name }}</span>
        <span v-if="environment?.descr">{{ ' - ' + environment.descr }}</span>
    </h1>
    <div v-if="loading">Loading...</div>
    <div v-else-if="error">{{ error }}</div>
    <div v-else>
        <div>
            <strong>ACTIVE PROFILE:</strong> {{ environmentProfile?.name }} - {{ environmentProfile?.descr }}
        </div>
        <div>
            <EnvironmentHistorySnapshot :record="environmentHistoryLatest" />
        </div>
        <div>
            <LiveChart :data="liveTempAlignedData" :opts="opts"></LiveChart>
        </div>
    </div>
    
</template>

<style scoped></style>