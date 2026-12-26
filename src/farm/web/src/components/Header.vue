<script setup lang="ts">
    defineOptions({ name: 'AppHeader' });
    import { MoonIcon, SunIcon } from '@heroicons/vue/24/solid'
    import { RouterLink } from 'vue-router'
    import { useDarkMode } from '../composables/useDarkMode';
    const { isDark, toggleDark } = useDarkMode();
</script>

<template>
    <div class="navbar bg-base-100 shadow-sm">
        <div class="flex-1">
            <RouterLink to="/" class="btn btn-ghost text-xl">CANgrow</RouterLink>
            <RouterLink to="/environments" class="btn btn-ghost btn-sm">Environments</RouterLink>
            <RouterLink to="/crops" class="btn btn-ghost btn-sm">Crops</RouterLink>
            <RouterLink to="/nodes" class="btn btn-ghost btn-sm">Nodes</RouterLink>
        </div>
        <div class="flex-none">
            <button class="btn btn-square btn-ghost" @click="toggleDark">
            <span v-if="isDark">
                <SunIcon class="size-6"></SunIcon>
            </span>
            <span v-else>
                <MoonIcon class="size-6"></MoonIcon>
            </span>

            </button>
        </div>
    </div>
</template>

<style scoped></style>
