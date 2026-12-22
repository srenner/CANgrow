<script setup lang="ts">
    import { computed } from 'vue';
    import { CpuChipIcon } from '@heroicons/vue/24/outline';
    import { useDateFormatter } from '@/composables/useDateFormatter';

    const props = defineProps<{
        status?: string | null;
        lastSeenAt?: number | null;
        size?: 'sm' | 'md';
    }>();

    const { formatDate } = useDateFormatter();

    const STATUS_CONFIG: Record<string, { label: string; colorClass: string }> = {
        online: { label: 'Online', colorClass: 'text-emerald-600 dark:text-emerald-400' },
        offline: { label: 'Offline', colorClass: 'text-gray-400 dark:text-gray-500' },
        faulted: { label: 'Faulted', colorClass: 'text-red-600 dark:text-red-400' },
        discovered: { label: 'Discovered', colorClass: 'text-amber-500 dark:text-amber-400' },
        assigned: { label: 'Assigned', colorClass: 'text-sky-600 dark:text-sky-400' },
    };

    const config = computed<{ label: string | null; colorClass: string }>(() => {
        if (props.status === null) {
            return { label: 'No node', colorClass: 'text-gray-400 dark:text-gray-500' };
        }
        const key = props.status?.toLowerCase();
        const match = key ? STATUS_CONFIG[key] : undefined;
        if (match) return match;
        return { label: null, colorClass: 'text-gray-400 dark:text-gray-500' };
    });

    const ariaLabel = computed(() =>
        config.value.label ? `CAN node ${config.value.label.toLowerCase()}` : 'CAN node',
    );
    const title = computed(() => {
        const base = config.value.label ? `CAN node: ${config.value.label}` : 'CAN node';
        if (props.lastSeenAt == null) return base;
        return `${base} · Last seen ${formatDate(props.lastSeenAt)}`;
    });

    const sizeClass = computed(() => (props.size === 'sm' ? 'size-4' : 'size-5'));
</script>

<template>
    <span
        class="inline-flex shrink-0 items-center"
        role="img"
        :aria-label="ariaLabel"
        :title="title"
    >
        <CpuChipIcon :class="[sizeClass, config.colorClass]" aria-hidden="true" />
    </span>
</template>
