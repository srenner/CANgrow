<script setup lang="ts">
import {
  ArrowPathIcon,
  Bars3Icon,
  ChevronDownIcon,
  ChevronUpIcon,
  XMarkIcon,
} from '@heroicons/vue/24/outline';
import type { WidgetState } from '@/composables/useDashboardLayout';
import type { WidgetKind } from './registry';
import WidgetIcon from './WidgetIcon.vue';

defineOptions({ name: 'WidgetShell' });

const props = defineProps<{
  widgetId: string;
  kind: WidgetKind;
  title: string;
  state: WidgetState;
  dragging?: boolean;
  dropPosition?: 'before' | 'after' | null;
}>();

const emit = defineEmits<{
  expand: [];
  minimize: [];
  dismiss: [];
  restore: [];
  'drag-start': [];
  'drag-end': [];
}>();

function onHandleDragStart(event: DragEvent): void {
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move';
    event.dataTransfer.setData('text/plain', props.widgetId);
  }
  emit('drag-start');
}
</script>

<template>
  <section
    :class="[
      'relative rounded-lg border border-gray-200 bg-white shadow-sm transition-colors dark:border-gray-800 dark:bg-gray-900',
      dragging ? 'opacity-50' : '',
      state === 'dismissed' ? 'opacity-60 transition hover:opacity-80' : '',
    ]"
  >
    <div
      v-if="dropPosition === 'before'"
      class="pointer-events-none absolute inset-x-2 -top-2 h-1 rounded-full bg-emerald-500"
      aria-hidden="true"
    ></div>
    <div
      v-if="dropPosition === 'after'"
      class="pointer-events-none absolute inset-x-2 -bottom-2 h-1 rounded-full bg-emerald-500"
      aria-hidden="true"
    ></div>

    <div
      v-if="state === 'dismissed'"
      class="flex min-h-11 items-stretch gap-2 px-3"
    >
      <!-- Accessibility tradeoff: reorder is drag-handle only, with no keyboard alternative yet. -->
      <span
        draggable="true"
        title="Drag to reorder"
        class="inline-flex cursor-grab touch-none items-center px-1 text-gray-400 select-none hover:text-gray-600 active:cursor-grabbing dark:text-gray-500 dark:hover:text-gray-300"
        aria-hidden="true"
        @dragstart="onHandleDragStart"
        @dragend="emit('drag-end')"
      >
        <Bars3Icon class="size-4" />
      </span>
      <span class="inline-flex min-w-0 items-center gap-2 self-center text-sm font-medium text-gray-500 dark:text-gray-400">
        <WidgetIcon :kind="kind" />
        <span class="truncate">{{ title }}</span>
      </span>
      <button
        type="button"
        class="btn btn-ghost btn-sm btn-square my-auto ml-auto text-gray-500 dark:text-gray-400"
        :title="`Restore ${title}`"
        :aria-label="`Restore ${title}`"
        @click="emit('restore')"
      >
        <ArrowPathIcon class="size-5" />
      </button>
    </div>

    <template v-else>
      <div
        :class="[
          'flex items-stretch gap-1 rounded-t-lg bg-gray-50 px-4 transition-colors hover:bg-gray-100 dark:bg-gray-800/60 dark:hover:bg-gray-800',
          state === 'full' ? 'border-b border-gray-200 dark:border-gray-800' : '',
        ]"
      >
        <!-- Accessibility tradeoff: reorder is drag-handle only, with no keyboard alternative yet. -->
        <span
          draggable="true"
          title="Drag to reorder"
          class="inline-flex cursor-grab touch-none items-center px-1 text-gray-400 select-none hover:text-gray-600 active:cursor-grabbing dark:text-gray-500 dark:hover:text-gray-300"
          aria-hidden="true"
          @dragstart="onHandleDragStart"
          @dragend="emit('drag-end')"
        >
          <Bars3Icon class="size-4" />
        </span>
        <button
          type="button"
          class="flex min-w-0 flex-1 cursor-pointer items-center py-3 text-left"
          :title="state === 'full' ? `Minimize ${title}` : `Expand ${title}`"
          :aria-label="state === 'full' ? `Minimize ${title}` : `Expand ${title}`"
          @click="state === 'full' ? emit('minimize') : emit('expand')"
        >
          <h3 class="inline-flex min-w-0 items-center gap-2 text-sm font-semibold text-gray-900 dark:text-gray-100">
            <WidgetIcon :kind="kind" />
            <span class="truncate">{{ title }}</span>
          </h3>
        </button>
        <button
          type="button"
          class="btn btn-ghost btn-sm btn-square my-auto shrink-0"
          :title="state === 'full' ? `Minimize ${title}` : `Expand ${title}`"
          :aria-label="state === 'full' ? `Minimize ${title}` : `Expand ${title}`"
          @click="state === 'full' ? emit('minimize') : emit('expand')"
        >
          <ChevronUpIcon v-if="state === 'full'" class="size-5" />
          <ChevronDownIcon v-else class="size-5" />
        </button>
        <button
          type="button"
          class="btn btn-ghost btn-sm btn-square my-auto shrink-0"
          :title="`Dismiss ${title}`"
          :aria-label="`Dismiss ${title}`"
          @click="emit('dismiss')"
        >
          <XMarkIcon class="size-5" />
        </button>
      </div>
      <div v-if="state === 'full'" class="px-4 pb-4">
        <slot />
      </div>
      <div
        class="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-b-lg border-t border-gray-200 bg-gray-50 px-4 py-2.5 dark:border-gray-800 dark:bg-gray-800/60"
      >
        <slot name="status" />
      </div>
    </template>
  </section>
</template>
