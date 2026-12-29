<script setup lang="ts">
import { computed, ref } from 'vue';
import type {
  ActiveTargets,
  EnvironmentStageSchedulePublic,
} from '@/api/types.gen';
import LightScheduleBar from '@/components/LightScheduleBar.vue';

defineOptions({ name: 'StageScheduleWidget' });

const props = defineProps<{
  schedule: EnvironmentStageSchedulePublic | null;
  activeTargets: ActiveTargets | null;
}>();

const dayLabels = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const showAllLightDays = ref(false);

const lightBands = computed(() =>
  (props.schedule?.bands ?? []).filter((band) => band.kind === 'light'),
);

const lightBandsByDay = computed(() =>
  dayLabels.map((_, day) => ({
    day,
    bands: lightBands.value.filter((band) => band.day === day),
  })),
);

const visibleLightBandsByDay = computed(() => {
  if (showAllLightDays.value || !props.activeTargets) return lightBandsByDay.value;
  return lightBandsByDay.value.filter((row) => row.day === props.activeTargets?.day);
});

function dayLabel(day: number): string {
  return dayLabels[day] ?? `Day ${day}`;
}
</script>

<template>
  <div class="pt-4">
    <p v-if="!schedule?.stage_name" class="text-xs text-gray-500 dark:text-gray-400">
      No active stage schedule.
    </p>
    <template v-else>
      <p class="text-xs font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">
        {{ schedule.stage_name }}
      </p>
      <p v-if="!lightBands.length" class="mt-2 text-xs text-gray-500 dark:text-gray-400">
        No light bands scheduled.
      </p>
      <div v-else class="mt-3 space-y-1.5">
        <LightScheduleBar
          v-for="(row, index) in visibleLightBandsByDay"
          :key="row.day"
          :day-label="dayLabel(row.day)"
          :bands="row.bands"
          :now-minute="activeTargets?.day === row.day ? activeTargets.minute : null"
          :show-axis="index === 0"
          :label="`${dayLabels[row.day]} light schedule`"
        />
        <button
          type="button"
          class="flex items-center gap-1 text-xs font-medium text-emerald-700 hover:underline dark:text-emerald-400"
          :aria-expanded="showAllLightDays"
          @click="showAllLightDays = !showAllLightDays"
        >
          <span
            class="inline-block transition-transform"
            :class="showAllLightDays ? 'rotate-90' : ''"
            aria-hidden="true"
          >▸</span>
          {{ showAllLightDays ? 'Show today only' : 'Show all days' }}
        </button>
      </div>
    </template>
  </div>
</template>
