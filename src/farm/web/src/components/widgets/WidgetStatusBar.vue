<script setup lang="ts">
defineOptions({ name: 'WidgetStatusBar' });
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-1.5 gap-y-1">
    <slot />
  </div>
</template>
