<script setup lang="ts">
import { computed } from 'vue';
import dashboardIcon from '@/assets/ai/placeholder-dashboard.svg?raw';
import greenhouseIcon from '@/assets/ai/placeholder-greenhouse.svg?raw';
import plantIcon from '@/assets/ai/placeholder-plant.svg?raw';

defineOptions({ name: 'EntityIcon' });

const props = defineProps<{
  kind: 'dashboard' | 'environment' | 'plant';
}>();

const icon = computed(() => {
  if (props.kind === 'environment') return greenhouseIcon;
  if (props.kind === 'plant') return plantIcon;
  return dashboardIcon;
});
</script>

<template>
  <span
    class="inline-flex size-8 shrink-0 items-center justify-center text-emerald-700 dark:text-emerald-300 [&_svg]:size-8"
    aria-hidden="true"
    v-html="icon"
  ></span>
</template>
