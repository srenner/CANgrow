<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import { RouterLink } from 'vue-router';
import { MoonIcon, SunIcon } from '@heroicons/vue/24/solid';
import { Cog6ToothIcon } from '@heroicons/vue/24/outline';
import { useDarkMode } from '../composables/useDarkMode';
import { useDashboardLive } from '../composables/useDashboardLive';
import { buildEnvironmentContents } from '../util/environmentContents';

defineOptions({ name: 'AppHeader' });

const { isDark, toggleDark } = useDarkMode();
const { environments, plants, crops } = useDashboardLive(['environments', 'plants', 'crops']);

const activeEnvironments = computed(() => {
  const contents = buildEnvironmentContents(
    environments.value ?? [],
    crops.value ?? [],
    plants.value ?? [],
  );
  return (environments.value ?? []).filter(
    (environment) =>
      environment.is_active && (contents.get(environment.id)?.plants.length ?? 0) > 0,
  );
});

const menuOpen = ref(false);
const menuRef = ref<HTMLElement | null>(null);

function closeMenu(): void {
  menuOpen.value = false;
}

function onDocumentClick(event: MouseEvent): void {
  if (!menuOpen.value) return;
  const target = event.target;
  if (target instanceof Node && menuRef.value?.contains(target)) return;
  closeMenu();
}

function onDocumentKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') closeMenu();
}

onMounted(() => {
  document.addEventListener('click', onDocumentClick);
  document.addEventListener('keydown', onDocumentKeydown);
});

onBeforeUnmount(() => {
  document.removeEventListener('click', onDocumentClick);
  document.removeEventListener('keydown', onDocumentKeydown);
});
</script>

<template>
  <div class="navbar bg-base-100 shadow-sm">
    <div class="flex min-w-0 flex-1 items-center gap-1">
      <RouterLink to="/" class="btn btn-ghost shrink-0 text-xl">CANgrow</RouterLink>
      <nav
        v-if="activeEnvironments.length"
        aria-label="Active environments"
        class="flex min-w-0 items-center gap-1 overflow-x-auto"
      >
        <RouterLink
          v-for="environment in activeEnvironments"
          :key="environment.id"
          :to="`/environment/${environment.id}`"
          class="btn btn-ghost shrink-0 whitespace-nowrap text-base"
        >
          {{ environment.name }}
        </RouterLink>
      </nav>
    </div>
    <div class="flex flex-none items-center gap-1">
      <div ref="menuRef" class="relative">
        <button
          type="button"
          class="btn btn-square btn-ghost"
          aria-label="Settings"
          aria-haspopup="menu"
          :aria-expanded="menuOpen"
          @click="menuOpen = !menuOpen"
        >
          <Cog6ToothIcon class="size-6" aria-hidden="true" />
        </button>
        <ul
          v-if="menuOpen"
          role="menu"
          class="menu dropdown-content absolute right-0 z-50 mt-2 w-44 rounded-box border border-gray-200 bg-base-100 p-1 shadow-lg dark:border-gray-800"
        >
          <li>
            <RouterLink to="/environments" @click="closeMenu">Environments</RouterLink>
          </li>
          <li>
            <RouterLink to="/crops" @click="closeMenu">Crops</RouterLink>
          </li>
          <li>
            <RouterLink to="/nodes" @click="closeMenu">Nodes</RouterLink>
          </li>
        </ul>
      </div>
      <button
        type="button"
        class="btn btn-square btn-ghost"
        :aria-label="isDark ? 'Switch to light mode' : 'Switch to dark mode'"
        @click="toggleDark"
      >
        <SunIcon v-if="isDark" class="size-6" aria-hidden="true" />
        <MoonIcon v-else class="size-6" aria-hidden="true" />
      </button>
    </div>
  </div>
</template>
