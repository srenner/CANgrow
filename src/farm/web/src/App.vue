<script setup lang="ts">
  import Header from './components/Header.vue';
</script>

<template>
  <div class="min-h-screen bg-white text-gray-900 dark:bg-(--color-bg-dark) dark:text-gray-100 transition-colors duration-300">
    <Header />
    <RouterView :key="$route.path" />
  </div>
</template>

<style scoped></style>
