<script setup lang="ts">
    import { computed } from 'vue';
    import CanChipGlyph from '@/components/CanChipGlyph.vue';
    import { nodeConnectivity, type NodeConnectivityValue } from '@/util/nodes';
    import { useDateFormatter } from '@/composables/useDateFormatter';

    const props = defineProps<{
        status?: string | null;
        lastSeenAt?: number | null;
        size?: 'sm' | 'md';
    }>();

    const { formatDate } = useDateFormatter();

    const STATUS_CONFIG: Record<NodeConnectivityValue, { label: string; colorClass: string }> = {
        online: { label: 'Online', colorClass: 'text-emerald-600 dark:text-emerald-400' },
        offline: { label: 'Offline', colorClass: 'text-gray-400 dark:text-gray-500' },
        unknown: { label: 'Unknown', colorClass: 'text-amber-500 dark:text-amber-400' },
    };

    const config = computed<{ label: string; colorClass: string }>(() => {
        if (props.status == null) {
            return { label: 'No node', colorClass: 'text-gray-400 dark:text-gray-500' };
        }
        const connectivity = nodeConnectivity(props.lastSeenAt);
        return STATUS_CONFIG[connectivity];
    });

    const ariaLabel = computed(() => `CAN node ${config.value.label.toLowerCase()}`);

    const title = computed(() => {
        const base = `CAN node: ${config.value.label}`;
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
        <svg
            xmlns="http://www.w3.org/2000/svg"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.5"
            :class="[sizeClass, config.colorClass]"
            aria-hidden="true"
        >
            <CanChipGlyph />
        </svg>
    </span>
</template>
