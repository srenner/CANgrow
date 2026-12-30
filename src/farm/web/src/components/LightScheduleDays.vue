<script setup lang="ts">
import { computed } from 'vue';
import type { EnvironmentStageSchedulePublic } from '@/api/types.gen';
import LightScheduleBar from '@/components/LightScheduleBar.vue';

defineOptions({ name: 'LightScheduleDays' });

const props = defineProps<{
  schedule: EnvironmentStageSchedulePublic | null;
  label: string;
}>();

const todayDay = computed(() => props.schedule?.active?.day ?? null);
const tomorrowDay = computed(() =>
  todayDay.value == null ? null : (todayDay.value + 1) % 7,
);

function lightBandsForDay(day: number | null) {
  const activeSchedule = props.schedule;
  if (!activeSchedule || day == null) return [];
  return (activeSchedule.bands ?? []).filter(
    (band) => band.kind === 'light' && band.day === day,
  );
}

const todayLightBands = computed(() => lightBandsForDay(todayDay.value));
const tomorrowLightBands = computed(() => lightBandsForDay(tomorrowDay.value));
</script>

<template>
  <div v-if="todayDay != null" class="w-full space-y-1.5">
    <LightScheduleBar
      :bands="todayLightBands"
      :now-minute="schedule?.active?.minute ?? null"
      :label="`${label} today light schedule`"
      day-label="Today"
      show-axis
      compact
    />
    <LightScheduleBar
      :bands="tomorrowLightBands"
      :label="`${label} tomorrow light schedule`"
      day-label="Tomorrow"
      compact
    />
  </div>
</template>
