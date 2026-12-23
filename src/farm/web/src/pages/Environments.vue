<script setup lang="ts">
    import { ref, onMounted, computed } from 'vue'
    import type { EnvironmentProfilePublic, EnvironmentPublic, NodePublic } from '@/api/types.gen';
    import { Environment as EnvironmentService, EnvironmentProfile as EnvironmentProfileService } from '@/api/sdk.gen';
    import EnvironmentCard from '@/components/EnvironmentCard.vue';
    import ProfileManager from '@/components/ProfileManager.vue';
    import { DEFAULT_SNAPSHOT_POLL_INTERVAL_MS, useEnvironmentSnapshots } from '@/composables/useEnvironmentSnapshots';

    const environments = ref<EnvironmentPublic[]>([]);
    const profiles = ref<EnvironmentProfilePublic[]>([]);
    const profilesLoaded = ref(false);
    const loading = ref(false);
    const error = ref<string | null>(null);
    const profileManagerOpen = ref(false);

    const profileNames = computed(
        () => new Map(profiles.value.map((profile) => [profile.id, profile.name])),
    );

    const nodesById = computed(
        () => new Map(nodes.value.map((node) => [node.id, node])),
    );

    function nodeFor(env: EnvironmentPublic): NodePublic | null | undefined {
        if (env.node_id == null) return null;
        return nodesById.value.get(env.node_id);
    }

    function profileLabel(env: EnvironmentPublic): string | undefined {
        if (!profilesLoaded.value) return undefined;
        if (env.environment_profile_id == null) return 'Unmanaged';
        return profileNames.value.get(env.environment_profile_id);
    }

    // Override the list refresh rate at build time with
    // VITE_ENVIRONMENT_SNAPSHOT_POLL_INTERVAL_MS.
    const snapshotPollIntervalMs =
        Number(import.meta.env.VITE_ENVIRONMENT_SNAPSHOT_POLL_INTERVAL_MS) || DEFAULT_SNAPSHOT_POLL_INTERVAL_MS;

    const { snapshots, nodes, error: snapshotsError } = useEnvironmentSnapshots({
        intervalMs: snapshotPollIntervalMs,
    });

    onMounted(() => {
        loadEnvironments();
        loadProfiles();
    });

    async function loadProfiles() {
        try {
            const { data, error: requestError } = await EnvironmentProfileService.listEnvironmentProfiles();
            if (requestError) throw requestError;
            profiles.value = data ?? [];
            profilesLoaded.value = true;
        }
        catch (err) {
            console.error(err);
        }
    }

    async function loadEnvironments() {
        loading.value = true;
        error.value = null;
        try {
            const response = await EnvironmentService.listEnvironments();
            if(response.data) {
                environments.value = response.data;
            }
        }
        catch (err) {
            error.value = err instanceof Error ? err.message : 'Failed to load environments';
        }
        finally {
            loading.value = false;
        }
    }

</script>

<template>
    <div class="mx-auto w-full max-w-5xl space-y-4 px-4 py-6">
        <div class="flex flex-wrap items-baseline justify-between gap-2">
            <h1><strong>ENVIRONMENTS</strong></h1>
            <div class="flex items-center gap-2">
                <span
                    v-if="!loading && !error && environments.length"
                    class="inline-flex items-center rounded-full bg-gray-100 px-2.5 py-0.5 text-xs font-medium tracking-wide text-gray-600 uppercase dark:bg-gray-800 dark:text-gray-300"
                >
                    {{ environments.length }} {{ environments.length === 1 ? 'environment' : 'environments' }}
                </span>
                <button
                    type="button"
                    class="rounded-md border border-gray-300 px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50 dark:border-gray-700 dark:text-gray-200 dark:hover:bg-gray-800"
                    @click="profileManagerOpen = true"
                >
                    Profiles
                </button>
            </div>
        </div>

        <p v-if="snapshotsError" class="text-xs text-amber-700 dark:text-amber-400">
            {{ snapshotsError }}
        </p>

        <div
            v-if="loading"
            class="rounded-lg border border-gray-200 bg-white px-4 py-6 text-sm text-gray-500 shadow-sm dark:border-gray-800 dark:bg-gray-900 dark:text-gray-400"
        >
            Loading environments…
        </div>
        <div
            v-else-if="error"
            class="rounded-lg border border-red-200 bg-red-50 px-4 py-6 text-sm text-red-700 shadow-sm dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300"
        >
            {{ error }}
        </div>
        <div
            v-else-if="environments.length === 0"
            class="rounded-lg border border-dashed border-gray-300 bg-white px-4 py-10 text-center shadow-sm dark:border-gray-700 dark:bg-gray-900"
        >
            <p class="text-sm font-medium text-gray-900 dark:text-gray-100">No environments yet.</p>
            <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
                Add an environment to start monitoring it.
            </p>
        </div>
        <div v-else class="space-y-3">
            <EnvironmentCard
                v-for="env in environments"
                :key="env.id"
                :env="env"
                :snapshot="snapshots.get(env.id)"
                :profile-label="profileLabel(env)"
                :node="nodeFor(env)"
            />
        </div>

        <ProfileManager
            :open="profileManagerOpen"
            @close="profileManagerOpen = false"
            @changed="loadProfiles"
        />
    </div>
</template>

<style scoped></style>
