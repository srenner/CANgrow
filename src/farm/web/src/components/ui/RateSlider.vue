<script setup lang="ts">
    import { computed, useId } from 'vue';

    defineOptions({ name: 'RateSlider' });

    const props = withDefaults(defineProps<{
        modelValue: number;
        min: number;
        max: number;
        step: number;
        label?: string;
        ariaLabel?: string;
    }>(), {
        label: '',
        ariaLabel: 'Data feed rate (time per point)',
    });

    const emit = defineEmits<{ 'update:modelValue': [value: number] }>();

    const inputId = useId();

    const value = computed({
        get: () => props.modelValue,
        set: (next: number) => emit('update:modelValue', next),
    });
</script>

<template>
    <div class="mt-2 flex items-center justify-end gap-2 text-xs">
        <label :for="inputId" class="text-gray-500 dark:text-gray-400">{{ label }}</label>
        <input
            :id="inputId"
            v-model.number="value"
            type="range"
            class="h-2 w-40 cursor-pointer accent-emerald-600"
            :min="min"
            :max="max"
            :step="step"
            :aria-label="ariaLabel"
        />
    </div>
</template>
