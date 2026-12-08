<script setup lang="ts">
import { computed } from 'vue';

interface Range {
    min: number;
    max: number;
}

const props = defineProps<{
    range: Range;
    value?: number | null;
    unit: string;
}>();

const span = computed(() => props.range.max - props.range.min);

const clamped = computed(() => {
    if (props.value == null) return null;
    return Math.min(Math.max(props.value, props.range.min), props.range.max);
});

const fraction = computed(() => {
    if (clamped.value == null) return 0.5;
    if (span.value <= 0) return 0.5;
    return (clamped.value - props.range.min) / span.value;
});

const outside = computed(
    () =>
        props.value != null &&
        (props.value < props.range.min || props.value > props.range.max),
);

function formatNumber(value: number): string {
    return Number.isInteger(value) ? String(value) : value.toFixed(1);
}

const ariaLabel = computed(() => {
    const range = `expected ${formatNumber(props.range.min)} to ${formatNumber(props.range.max)} ${props.unit}`;
    if (props.value == null) return range;
    return `${props.value.toFixed(1)} ${props.unit}, ${range}`;
});
</script>

<template>
    <div class="flex items-center gap-1.5" :aria-label="ariaLabel" role="img">
        <span class="w-6 text-right text-[10px] leading-none tabular-nums text-gray-500 dark:text-gray-400">
            {{ formatNumber(range.min) }}
        </span>
        <div class="relative h-2 w-20 rounded-full bg-gray-200 dark:bg-gray-700">
            <div class="absolute inset-0 rounded-full bg-emerald-300/80 dark:bg-emerald-600/70"></div>
            <span
                v-if="value != null"
                class="absolute -top-[6px] size-0 -translate-x-1/2 border-x-[5px] border-x-transparent border-t-[6px] drop-shadow"
                :class="outside ? 'border-t-red-500' : 'border-t-gray-700 dark:border-t-gray-200'"
                :style="{ left: `${fraction * 100}%` }"
            ></span>
        </div>
        <span class="w-6 text-[10px] leading-none tabular-nums text-gray-500 dark:text-gray-400">
            {{ formatNumber(range.max) }}
        </span>
    </div>
</template>
