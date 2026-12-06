<script setup lang="ts">
  import { useRouter } from 'vue-router';
  import { ChevronRightIcon } from '@heroicons/vue/24/outline';
  import greenhouseIcon from '@/assets/ai/placeholder-greenhouse.svg?raw';
  import type { EnvironmentPublic } from '@/api/types.gen';

  const props = defineProps<{ env: EnvironmentPublic }>();
  const router = useRouter();

  function goToEnvironment() {
    router.push('/environment/' + props.env.id);
  }
</script>

<template>
  <article
    class="flex flex-col gap-4 rounded-lg border border-gray-200 bg-white p-4 shadow-sm transition hover:border-gray-300 hover:shadow-md dark:border-gray-800 dark:bg-gray-900 dark:hover:border-gray-700 sm:flex-row sm:items-center"
  >
    <button
      type="button"
      :aria-label="`View details for ${env.name}`"
      class="inline-flex size-24 shrink-0 cursor-pointer items-center justify-center rounded-md bg-gradient-to-br from-emerald-50 to-lime-100 text-emerald-700 ring-1 ring-emerald-200/70 ring-inset transition hover:from-emerald-100 hover:to-lime-200 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 focus-visible:ring-offset-2 dark:from-emerald-950/60 dark:to-lime-900/30 dark:text-emerald-300 dark:ring-emerald-900/60 dark:hover:from-emerald-900/70 dark:hover:to-lime-900/50 dark:focus-visible:ring-offset-gray-900 sm:size-20"
      @click="goToEnvironment"
    >
      <span class="[&_svg]:size-14 sm:[&_svg]:size-12" v-html="greenhouseIcon" aria-hidden="true"></span>
    </button>

    <div class="min-w-0 flex-1">
      <div class="flex flex-wrap items-center gap-x-3 gap-y-1">
        <h2 class="truncate text-lg font-semibold text-gray-900 dark:text-gray-100">
          {{ env.name }}
        </h2>
        <span
          class="inline-flex items-center gap-1.5 rounded-full bg-gray-100 px-2 py-0.5 text-[11px] font-medium tracking-wide text-gray-600 uppercase dark:bg-gray-800 dark:text-gray-300"
        >
          <span
            class="size-2 rounded-full"
            :class="env.is_active ? 'bg-emerald-500' : 'bg-gray-400 dark:bg-gray-600'"
            aria-hidden="true"
          ></span>
          {{ env.is_active ? 'Active' : 'Inactive' }}
        </span>
      </div>

      <p class="mt-1 line-clamp-2 text-sm text-gray-600 dark:text-gray-400">
        {{ env.descr || 'No description.' }}
      </p>

      <dl class="mt-3 flex flex-wrap items-baseline gap-x-6 gap-y-2 text-sm">
        <div class="flex items-baseline gap-2">
          <dt class="text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">CAN</dt>
          <dd class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
            {{ env.can_id || '—' }}
          </dd>
        </div>
        <div class="flex items-baseline gap-2">
          <dt class="text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">Profile</dt>
          <dd class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
            {{ env.environment_profile_id ?? '—' }}
          </dd>
        </div>
      </dl>
    </div>

    <button
      type="button"
      :aria-label="`View details for ${env.name}`"
      class="inline-flex shrink-0 cursor-pointer items-center gap-1 self-start rounded-md border border-gray-200 bg-gray-50 px-3 py-1.5 text-sm font-medium text-gray-700 transition hover:border-emerald-300 hover:bg-emerald-50 hover:text-emerald-800 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 focus-visible:ring-offset-2 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 dark:hover:border-emerald-700 dark:hover:bg-emerald-950/40 dark:hover:text-emerald-300 dark:focus-visible:ring-offset-gray-900 sm:self-center"
      @click="goToEnvironment"
    >
      Details
      <ChevronRightIcon class="size-4" aria-hidden="true" />
    </button>
  </article>
</template>

<style scoped></style>
