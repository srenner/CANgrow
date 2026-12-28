<script setup lang="ts">
import {
  ArrowPathIcon,
  Bars3Icon,
  ChevronDownIcon,
  ChevronUpIcon,
  XMarkIcon,
} from '@heroicons/vue/24/outline';
import type { WidgetState } from '@/composables/useDashboardLayout';

defineOptions({ name: 'WidgetShell' });

const props = defineProps<{
  widgetId: string;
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
      'relative rounded-lg border bg-white shadow-sm transition-colors dark:bg-gray-900',
      dropPosition
        ? 'border-emerald-400 dark:border-emerald-600'
        : 'border-gray-200 dark:border-gray-800',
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
      <span class="truncate self-center text-sm font-medium text-gray-500 dark:text-gray-400">{{ title }}</span>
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

    <div
      v-else-if="state === 'status'"
      class="flex items-stretch gap-1 rounded-lg bg-gray-50 px-4 transition-colors hover:bg-gray-100 dark:bg-gray-800/60 dark:hover:bg-gray-800"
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
        class="flex min-w-0 flex-1 cursor-pointer flex-wrap items-center gap-x-4 gap-y-2 py-3 text-left"
        :title="`Expand ${title}`"
        :aria-label="`Expand ${title}`"
        @click="emit('expand')"
      >
        <h3 class="text-sm font-semibold text-gray-900 dark:text-gray-100">{{ title }}</h3>
        <div class="min-w-0 flex-1">
          <slot name="status" />
        </div>
      </button>
      <button
        type="button"
        class="btn btn-ghost btn-sm btn-square my-auto shrink-0"
        :title="`Expand ${title}`"
        :aria-label="`Expand ${title}`"
        @click="emit('expand')"
      >
        <ChevronDownIcon class="size-5" />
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

    <template v-else>
      <div
        class="flex items-stretch gap-1 rounded-t-lg border-b border-gray-200 bg-gray-50 px-4 transition-colors hover:bg-gray-100 dark:border-gray-800 dark:bg-gray-800/60 dark:hover:bg-gray-800"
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
          :title="`Minimize ${title}`"
          :aria-label="`Minimize ${title}`"
          @click="emit('minimize')"
        >
          <h3 class="text-sm font-semibold text-gray-900 dark:text-gray-100">
            {{ title }}
          </h3>
        </button>
        <button
          type="button"
          class="btn btn-ghost btn-sm btn-square my-auto shrink-0"
          :title="`Minimize ${title}`"
          :aria-label="`Minimize ${title}`"
          @click="emit('minimize')"
        >
          <ChevronUpIcon class="size-5" />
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
      <div class="px-4 pb-4">
        <slot />
      </div>
    </template>
  </section>
</template>
