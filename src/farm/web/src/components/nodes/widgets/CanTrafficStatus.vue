<script setup lang="ts">
defineOptions({ name: 'CanTrafficStatus' })

defineProps<{
  frameCount: number
  paused: boolean
  unavailableMessage: string | null
}>()
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-gray-600 dark:text-gray-400">
    <template v-if="unavailableMessage">
      <span>{{ unavailableMessage }}</span>
    </template>
    <template v-else>
      <span class="tabular-nums">
        {{ frameCount }} {{ frameCount === 1 ? 'frame' : 'frames' }} buffered
      </span>
      <span v-if="paused" class="font-medium text-amber-700 dark:text-amber-400">Paused</span>
      <span v-else class="inline-flex items-center gap-1.5">
        <span class="size-2 rounded-full bg-emerald-500" aria-hidden="true"></span>
        Live
      </span>
    </template>
  </div>
</template>
