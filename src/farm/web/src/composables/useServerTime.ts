import { computed, ref } from 'vue';
import { System as SystemService } from '@/api/sdk.gen';

const timezone = ref<string | null>(null);
const utcOffsetMinutes = ref(0);
const loaded = ref(false);

let request: Promise<void> | null = null;
const formatterCache = new Map<string, Intl.DateTimeFormat>();

function load(): Promise<void> {
  if (request) return request;

  request = SystemService.getSystemTime()
    .then(({ data }) => {
      if (data) {
        timezone.value = data.timezone ?? null;
        utcOffsetMinutes.value = data.utc_offset_minutes ?? 0;
      }
    })
    .catch(() => {
      // Fall back to UTC; the UI still renders rather than blocking on the clock.
    })
    .finally(() => {
      loaded.value = true;
      request = null;
    });

  return request;
}

function formatter(options: Intl.DateTimeFormatOptions): Intl.DateTimeFormat {
  const zone = timezone.value;
  const key = `${zone ?? `offset:${utcOffsetMinutes.value}`}|${JSON.stringify(options)}`;
  const cached = formatterCache.get(key);
  if (cached) return cached;

  const created = new Intl.DateTimeFormat(undefined, {
    ...options,
    timeZone: zone ?? 'UTC',
  });
  formatterCache.set(key, created);
  return created;
}

function shift(epochMs: number): number {
  if (timezone.value) return epochMs;
  return epochMs + utcOffsetMinutes.value * 60_000;
}

export function useServerTime() {
  if (!loaded.value && !request) {
    void load();
  }

  const clockLabel = computed(() => timezone.value ?? `UTC${utcOffsetMinutes.value >= 0 ? '+' : ''}${utcOffsetMinutes.value / 60}`);

  function formatTime(epochMs: number, withSeconds = false): string {
    return formatter({
      hour: '2-digit',
      minute: '2-digit',
      ...(withSeconds ? { second: '2-digit' as const } : {}),
    }).format(shift(epochMs));
  }

  function formatDateTime(epochMs: number): string {
    return formatter({
      dateStyle: 'medium',
      timeStyle: 'medium',
    }).format(shift(epochMs));
  }

  function formatDay(epochMs: number): string {
    return formatter({
      dateStyle: 'medium',
    }).format(shift(epochMs));
  }

  return {
    loaded,
    timezone,
    utcOffsetMinutes,
    clockLabel,
    formatTime,
    formatDateTime,
    formatDay,
    reload: load,
  };
}
