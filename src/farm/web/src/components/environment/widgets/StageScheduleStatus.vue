<script setup lang="ts">
defineOptions({ name: 'StageScheduleStatus' });

defineProps<{
  stageName: string | null;
}>();
</script>

<template>
  <span class="text-sm text-gray-600 dark:text-gray-400">
    {{ stageName ?? 'No active stage' }}
  </span>
</template>
