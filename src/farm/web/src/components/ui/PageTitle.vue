<script setup lang="ts">
defineOptions({ name: 'PageTitle' });

withDefaults(
  defineProps<{
    title?: string;
  }>(),
  {
    title: '',
  },
);
</script>

<template>
  <header class="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
    <h1
      class="flex min-w-0 flex-wrap items-center gap-x-2 text-xl font-semibold text-gray-900 dark:text-gray-100"
    >
      <slot name="leading" />
      <slot>{{ title }}</slot>
      <slot name="meta" />
    </h1>
    <div v-if="$slots.actions" class="flex flex-wrap items-center gap-3 text-sm">
      <slot name="actions" />
    </div>
  </header>
</template>
