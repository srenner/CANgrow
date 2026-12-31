<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import type { FirmwareReleasePublic } from '@/api/types.gen';
import { Firmware as FirmwareService } from '@/api/sdk.gen';
import { apiErrorMessage } from '@/util/apiError';
import { formatDateTime } from '@/util/dates';
import { downloadBase64File, readFileAsBase64 } from '@/util/firmwareDownload';

const releases = ref<FirmwareReleasePublic[]>([]);
const loading = ref(false);
const releaseGroups = computed(() => [
  {
    key: 'environment',
    title: 'Environment releases',
    releases: releases.value.filter((release) => release.node_type === 'environment'),
  },
  {
    key: 'plant',
    title: 'Plant releases',
    releases: releases.value.filter((release) => release.node_type === 'plant'),
  },
]);
const busy = ref(false);
const error = ref<string | null>(null);

async function loadReleases(): Promise<void> {
  loading.value = true;
  error.value = null;
  try {
    const { data, error: requestError } = await FirmwareService.listFirmwareReleases();
    if (requestError) throw requestError;
    releases.value = data ?? [];
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to load firmware releases.');
  } finally {
    loading.value = false;
  }
}

async function uploadRelease(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;
  busy.value = true;
  error.value = null;
  try {
    const content = await readFileAsBase64(file);
    const { error: requestError } = await FirmwareService.uploadFirmwareRelease({
      body: { filename: file.name, content_base64: content },
    });
    if (requestError) throw requestError;
    await loadReleases();
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to upload the firmware release.');
  } finally {
    busy.value = false;
    input.value = '';
  }
}

async function downloadRelease(filename: string): Promise<void> {
  busy.value = true;
  error.value = null;
  try {
    const { data, error: requestError } = await FirmwareService.downloadFirmwareRelease({
      path: { filename },
    });
    if (requestError) throw requestError;
    if (data) downloadBase64File(data.filename, data.content_base64);
  } catch (err) {
    error.value = apiErrorMessage(err, 'Unable to download the firmware release.');
  } finally {
    busy.value = false;
  }
}

onMounted(() => {
  void loadReleases();
});
</script>

<template>
  <section class="space-y-3 border-t border-gray-200 pt-3 dark:border-gray-800">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <div>
        <h3 class="text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
          Firmware releases
        </h3>
        <p class="text-xs text-gray-500 dark:text-gray-400">
          Upload a generic release zip downloaded from the CANgrow site.
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <label
          class="cursor-pointer rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700"
          :class="busy ? 'opacity-60' : ''"
        >
          Upload release
          <input
            type="file"
            accept=".zip,application/zip"
            class="sr-only"
            :disabled="busy"
            @change="uploadRelease"
          />
        </label>
      </div>
    </div>

    <p v-if="error" class="text-sm text-red-700 dark:text-red-300">{{ error }}</p>
    <p v-if="loading" class="text-sm text-gray-500 dark:text-gray-400">Loading releases…</p>
    <template v-else>
      <div v-for="group in releaseGroups" :key="group.key" class="space-y-2">
        <h4 class="text-xs font-semibold tracking-wide text-gray-500 uppercase dark:text-gray-400">
          {{ group.title }}
        </h4>
        <p v-if="!group.releases.length" class="text-sm text-gray-500 dark:text-gray-400">
          No {{ group.key }} releases uploaded.
        </p>
        <div
          v-else
          class="overflow-x-auto rounded-md border border-gray-200 dark:border-gray-800"
        >
          <table class="min-w-full text-left text-sm">
            <thead class="bg-gray-50 text-xs text-gray-500 dark:bg-gray-800 dark:text-gray-400">
              <tr>
                <th class="px-3 py-2 font-medium">Release</th>
                <th class="px-3 py-2 font-medium">Uploaded</th>
                <th class="px-3 py-2 font-medium"></th>
              </tr>
            </thead>
            <tbody class="divide-y divide-gray-100 dark:divide-gray-800">
              <tr v-for="release in group.releases" :key="release.filename">
                <td class="px-3 py-2 font-medium text-gray-900 dark:text-gray-100">{{ release.filename }}</td>
                <td class="px-3 py-2 text-gray-600 dark:text-gray-400">{{ formatDateTime(release.uploaded_at) }}</td>
                <td class="px-3 py-2 text-right">
                  <button
                    type="button"
                    class="text-xs font-medium text-emerald-700 hover:underline disabled:opacity-60 dark:text-emerald-400"
                    :disabled="busy"
                    @click="downloadRelease(release.filename)"
                  >
                    Download
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </template>
  </section>
</template>

<style scoped></style>
