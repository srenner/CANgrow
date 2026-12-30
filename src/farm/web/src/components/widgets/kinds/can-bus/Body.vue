<script setup lang="ts">
import NodeMap from '@/components/widgets/kinds/can-bus/parts/NodeMap.vue';
import CanBusPanel from '@/components/widgets/kinds/can-bus/parts/CanBusPanel.vue';
import type { CanBusFullData } from '@/components/widgets/data/types';

defineOptions({ name: 'CanBusBody' });

defineProps<{
  data: CanBusFullData;
}>();
</script>

<template>
  <div class="space-y-3 pt-3">
    <CanBusPanel
      :summary="data.summary"
      :system-status="data.systemStatus"
      :frames="data.frames"
      :nodes="data.nodes ?? []"
      :paused="data.paused"
      :unavailable-message="data.unavailableMessage"
      :summary-error="data.summaryError"
      @toggle-pause="data.togglePause()"
      @clear="data.clearFrames()"
    />
    <section
      aria-labelledby="can-bus-node-map-heading"
      class="border-t border-gray-200 pt-3 dark:border-gray-800"
    >
      <h4
        id="can-bus-node-map-heading"
        class="text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400"
      >
        Node map
      </h4>
      <NodeMap
        :nodes="data.nodes ?? []"
        :environments="data.environments"
        :plants="data.plants"
        :crops="data.crops"
        :system-status="data.systemStatus"
        :service-status-error="data.systemStatusError"
        :refresh-topics="data.refreshTopics"
      />
    </section>
  </div>
</template>
