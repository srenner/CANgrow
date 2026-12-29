import { ref } from 'vue';

export const DATA_RATE_WINDOW_MS = 5000;
const DATA_RATE_UPDATE_INTERVAL_MS = 250;
const encoder = new TextEncoder();

const dataRateBytesPerSecond = ref(0);
const rateSamples: { at: number; bytes: number }[] = [];
let rateTimer: number | null = null;
let rateWarmup = false;
let lastRateByteAt = 0;

function pruneRateSamples(now: number): void {
  while (
    rateSamples.length > 0 &&
    now - rateSamples[0]!.at > DATA_RATE_WINDOW_MS
  ) {
    rateSamples.shift();
  }
}

function rateFromSamples(): number {
  const count = rateSamples.length;
  if (count < 2) return 0;

  const t0 = rateSamples[0]!.at;
  let cumulative = 0;
  let sumT = 0;
  let sumBytes = 0;
  let sumTT = 0;
  let sumTB = 0;

  for (const sample of rateSamples) {
    cumulative += sample.bytes;
    const t = (sample.at - t0) / 1000;
    sumT += t;
    sumBytes += cumulative;
    sumTT += t * t;
    sumTB += t * cumulative;
  }

  const denominator = count * sumTT - sumT * sumT;
  if (denominator <= 0) return 0;
  return Math.max(0, (count * sumTB - sumT * sumBytes) / denominator);
}

function updateDataRate(): void {
  const now = performance.now();
  if (rateWarmup) {
    rateWarmup = false;
    return;
  }
  pruneRateSamples(now);
  if (rateSamples.length < 2) {
    dataRateBytesPerSecond.value = 0;
    if (
      now - lastRateByteAt >= DATA_RATE_WINDOW_MS &&
      rateTimer !== null
    ) {
      window.clearInterval(rateTimer);
      rateTimer = null;
    }
    return;
  }
  dataRateBytesPerSecond.value = rateFromSamples();
}

export function recordDataBytes(bytes: number): void {
  if (bytes <= 0) return;
  const now = performance.now();
  lastRateByteAt = now;
  if (rateTimer === null && typeof window !== 'undefined') {
    rateSamples.length = 0;
    rateWarmup = true;
    rateTimer = window.setInterval(updateDataRate, DATA_RATE_UPDATE_INTERVAL_MS);
  }
  if (!rateWarmup) {
    rateSamples.push({ at: now, bytes });
  }
}

export function recordTextBytes(raw: unknown): void {
  const text = typeof raw === 'string' ? raw : String(raw);
  recordDataBytes(encoder.encode(text).length);
}

export function recordJsonBytes(data: unknown): void {
  recordTextBytes(JSON.stringify(data ?? null));
}

export function useDataRate() {
  return { dataRateBytesPerSecond };
}
