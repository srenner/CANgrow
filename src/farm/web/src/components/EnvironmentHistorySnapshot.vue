<script setup lang="ts">
    import { useDateFormatter } from '@/composables/useDateFormatter';
    import RangeBar from '@/components/RangeBar.vue';
    import type { EnvironmentHistoryPublic } from '@/api/types.gen';

    interface Range {
        min: number;
        max: number;
    }

    defineProps<{
        record?: EnvironmentHistoryPublic;
        temperatureRange?: Range | null;
        humidityRange?: Range | null;
        embedded?: boolean;
    }>();

    const { formatDate } = useDateFormatter();

    function formatStatus(value: boolean | null | undefined): string {
        if (value == null) return '—';
        return value ? 'On' : 'Off';
    }

    function statusDotClass(value: boolean | null | undefined, onClass: string): string {
        return value ? onClass : 'bg-gray-300 dark:bg-gray-600';
    }

    function formatMeasurement(value: number | null | undefined, unit: string): string {
        return value == null ? '—' : `${value.toFixed(1)} ${unit}`;
    }
</script>

<template>
    <div
        v-if="record"
        :class="[
            'flex flex-wrap items-center gap-x-6 gap-y-2 text-sm',
            embedded ? '' : 'rounded-lg border border-gray-200 bg-white px-4 py-3 shadow-sm dark:border-gray-800 dark:bg-gray-900',
        ]"
    >
        <div class="flex items-center gap-2 whitespace-nowrap">
            <span class="w-10 shrink-0 text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">Light</span>
            <span class="inline-flex items-center gap-1.5 font-semibold text-gray-900 dark:text-gray-100">
                <span class="size-2 rounded-full" :class="statusDotClass(record.light_status, 'bg-amber-400')" aria-hidden="true"></span>
                {{ formatStatus(record.light_status) }}
            </span>
        </div>
        <div class="flex items-center gap-2 whitespace-nowrap">
            <span class="w-10 shrink-0 text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">Heat</span>
            <span class="inline-flex items-center gap-1.5 font-semibold text-gray-900 dark:text-gray-100">
                <span class="size-2 rounded-full" :class="statusDotClass(record.heat_status, 'bg-orange-500')" aria-hidden="true"></span>
                {{ formatStatus(record.heat_status) }}
            </span>
        </div>
        <div class="flex items-center gap-2 whitespace-nowrap">
            <span class="w-10 shrink-0 text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">Temp</span>
            <span class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
                {{ formatMeasurement(record.temperature, '°C') }}
            </span>
            <RangeBar
                v-if="temperatureRange"
                :range="temperatureRange"
                :value="record.temperature"
                unit="°C"
            />
        </div>
        <div class="flex items-center gap-2 whitespace-nowrap">
            <span class="w-10 shrink-0 text-[11px] font-medium tracking-wide text-gray-500 uppercase dark:text-gray-400">Humid</span>
            <span class="font-semibold tabular-nums text-gray-900 dark:text-gray-100">
                {{ formatMeasurement(record.humidity, '%') }}
            </span>
            <RangeBar
                v-if="humidityRange"
                :range="humidityRange"
                :value="record.humidity"
                unit="%"
            />
        </div>
        <div class="w-full whitespace-nowrap text-xs tabular-nums text-gray-500 dark:text-gray-400 sm:ml-auto sm:w-auto">
            as of {{ formatDate(record.datetime) }}
        </div>
    </div>
</template>

<style scoped></style>
