<script setup lang="ts">
    import { useDateFormatter } from '@/composables/useDateFormatter';
    defineProps(['record']);
    const { formatDate } = useDateFormatter();

    // get environment history

    /*
        id: int | None = Field(default=None, primary_key=True)
        environment_id: int | None = Field(default=None, foreign_key="environment.id")
        light_status: bool | None
        heat_status: bool | None
        temperature: float | None
        humidity: float | None
        gas: float | None
        datetime: int = Field(default=int(time.time()))
    */

    // use the history record datetime instead
</script>

<template>
    <div v-if="record">
        light: {{ record.light_status }}
        <br>
        heat: {{ record.heat_status }}
        <br>
        temp: {{ record.temperature != null ? record.temperature.toFixed(1) : '—' }}
        <br>
        humid: {{ record.humidity != null ? record.humidity.toFixed(1) : '—' }}
        <br>
        as of {{ formatDate(record.datetime) }}
    </div>
</template>

<style scoped>

</style>