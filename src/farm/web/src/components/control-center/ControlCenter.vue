<script setup lang="ts">
defineOptions({ name: 'ControlCenter' });
</script>

<template>
  <section aria-label="Dashboard widgets" class="space-y-3">
    <slot />
  </section>
</template>
