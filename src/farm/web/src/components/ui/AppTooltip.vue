<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, useId, useSlots, watch } from 'vue';

defineOptions({ name: 'AppTooltip' });

type Placement = 'top' | 'bottom';

const props = withDefaults(
  defineProps<{
    content?: string | number | null;
    placement?: Placement;
    disabled?: boolean;
    focusable?: boolean;
  }>(),
  {
    content: null,
    placement: 'top',
    disabled: false,
    focusable: true,
  },
);

const slots = useSlots();
const tooltipId = useId();
const wrapperRef = ref<HTMLElement | null>(null);
const tooltipRef = ref<HTMLElement | null>(null);
const hovered = ref(false);
const focused = ref(false);
const position = ref({ top: 0, left: 0 });

const hasContent = computed(() => Boolean(slots.content) || props.content != null);
const visible = computed(
  () => !props.disabled && hasContent.value && (hovered.value || focused.value),
);

let resizeObserver: ResizeObserver | null = null;

function updatePosition(): void {
  const trigger = wrapperRef.value;
  if (!trigger) return;

  const rect = trigger.getBoundingClientRect();
  const tooltip = tooltipRef.value;
  const width = tooltip?.offsetWidth ?? 0;
  const height = tooltip?.offsetHeight ?? 0;
  const gap = 8;

  let placement = props.placement;
  if (
    placement === 'top' &&
    rect.top - height - gap < gap &&
    rect.bottom + height + gap <= window.innerHeight - gap
  ) {
    placement = 'bottom';
  } else if (
    placement === 'bottom' &&
    rect.bottom + height + gap > window.innerHeight - gap &&
    rect.top - height - gap >= gap
  ) {
    placement = 'top';
  }

  const maxLeft = Math.max(gap, window.innerWidth - width - gap);
  const left = Math.min(Math.max(rect.left + rect.width / 2 - width / 2, gap), maxLeft);
  const top = placement === 'top' ? rect.top - height - gap : rect.bottom + gap;

  position.value = { top, left };
}

function teardownListeners(): void {
  window.removeEventListener('scroll', updatePosition, true);
  window.removeEventListener('resize', updatePosition);
  resizeObserver?.disconnect();
  resizeObserver = null;
}

function onFocusOut(event: FocusEvent): void {
  const next = event.relatedTarget;
  if (!(next instanceof Node) || !wrapperRef.value?.contains(next)) {
    focused.value = false;
  }
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    hovered.value = false;
    focused.value = false;
  }
}

watch(
  visible,
  async (isVisible) => {
    teardownListeners();
    if (!isVisible) return;

    await nextTick();
    updatePosition();
    window.addEventListener('scroll', updatePosition, true);
    window.addEventListener('resize', updatePosition);
    if (typeof ResizeObserver !== 'undefined') {
      resizeObserver = new ResizeObserver(updatePosition);
      if (wrapperRef.value) resizeObserver.observe(wrapperRef.value);
      if (tooltipRef.value) resizeObserver.observe(tooltipRef.value);
    }
  },
  { flush: 'post' },
);

watch(
  () => [props.content, props.placement],
  async () => {
    if (!visible.value) return;
    await nextTick();
    updatePosition();
  },
);

onBeforeUnmount(teardownListeners);
</script>

<template>
  <span
    ref="wrapperRef"
    class="inline-flex"
    :tabindex="focusable ? 0 : undefined"
    :aria-describedby="visible ? tooltipId : undefined"
    @mouseenter="hovered = true"
    @mouseleave="hovered = false"
    @focusin="focused = true"
    @focusout="onFocusOut"
    @keydown="onKeydown"
  >
    <slot name="trigger" />
  </span>

  <Teleport to="body">
    <div
      v-if="visible"
      :id="tooltipId"
      ref="tooltipRef"
      role="tooltip"
      class="pointer-events-none fixed z-50 max-w-xs rounded-md bg-gray-900 px-2 py-1 text-xs font-medium whitespace-nowrap text-white shadow-lg dark:bg-gray-100 dark:text-gray-900"
      :style="{ top: `${position.top}px`, left: `${position.left}px` }"
    >
      <slot name="content">{{ content }}</slot>
    </div>
  </Teleport>
</template>
