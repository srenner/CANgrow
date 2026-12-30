<script setup lang="ts">
import { computed, type Component } from 'vue';
import { RouterLink, type RouteLocationRaw } from 'vue-router';
import {
  CheckCircleIcon,
  ExclamationTriangleIcon,
  InformationCircleIcon,
  XCircleIcon,
} from '@heroicons/vue/24/outline';

defineOptions({ name: 'StatusChip' });

export type StatusTone = 'neutral' | 'info' | 'success' | 'warning' | 'danger';

const props = withDefaults(defineProps<{
  to?: RouteLocationRaw;
  tone?: StatusTone;
  /** Heroicon override; undefined uses the tone default, false hides the icon. */
  icon?: Component | false;
  dot?: boolean;
  title?: string;
  ariaLabel?: string;
}>(), {
  tone: 'neutral',
  dot: false,
});

const TONE_ICONS: Record<StatusTone, Component | null> = {
  neutral: null,
  info: InformationCircleIcon,
  success: CheckCircleIcon,
  warning: ExclamationTriangleIcon,
  danger: XCircleIcon,
};

const TONE_CLASSES: Record<StatusTone, string> = {
  neutral: 'border-gray-200 bg-gray-50 text-gray-600 dark:border-gray-800 dark:bg-gray-800/60 dark:text-gray-300',
  info: 'border-sky-200 bg-sky-50 text-sky-800 dark:border-sky-900/70 dark:bg-sky-950/40 dark:text-sky-300',
  success: 'border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-900/70 dark:bg-emerald-950/40 dark:text-emerald-300',
  warning: 'border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-900/70 dark:bg-amber-950/40 dark:text-amber-300',
  danger: 'border-red-200 bg-red-50 text-red-800 dark:border-red-900/70 dark:bg-red-950/40 dark:text-red-300',
};

const resolvedIcon = computed<Component | null>(() => {
  if (props.icon === false) return null;
  return props.icon ?? TONE_ICONS[props.tone];
});

const chipClasses = computed(() => [
  'inline-flex cursor-default items-center gap-1.5 whitespace-nowrap rounded-full border px-2 py-0.5 text-sm leading-5 font-mono font-medium select-text',
  TONE_CLASSES[props.tone],
]);

const linkClasses = [
  'inline-flex items-center gap-1.5 text-sm leading-5 font-mono font-medium whitespace-nowrap',
  'text-emerald-700 underline decoration-emerald-700/50 underline-offset-2',
  'hover:text-emerald-800 hover:decoration-emerald-800',
  'focus-visible:rounded-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-600',
  'dark:text-emerald-400 dark:decoration-emerald-400/50 dark:hover:text-emerald-300 dark:hover:decoration-emerald-300',
];
</script>

<template>
  <RouterLink
    v-if="to"
    :to="to"
    :title="title"
    :aria-label="ariaLabel"
    :class="linkClasses"
  >
    <slot name="icons">
      <component
        :is="resolvedIcon"
        v-if="resolvedIcon"
        class="size-4 shrink-0"
        aria-hidden="true"
      />
      <span
        v-else-if="dot"
        class="size-1.5 shrink-0 rounded-full bg-current"
        aria-hidden="true"
      ></span>
    </slot>
    <span class="inline-flex translate-y-px items-center gap-1.5"><slot /></span>
  </RouterLink>
  <span
    v-else
    :title="title"
    :aria-label="ariaLabel"
    :class="chipClasses"
  >
    <slot name="icons">
      <component
        :is="resolvedIcon"
        v-if="resolvedIcon"
        class="size-4 shrink-0"
        aria-hidden="true"
      />
      <span
        v-else-if="dot"
        class="size-1.5 shrink-0 rounded-full bg-current"
        aria-hidden="true"
      ></span>
    </slot>
    <span class="inline-flex translate-y-px items-center gap-1.5"><slot /></span>
  </span>
</template>
