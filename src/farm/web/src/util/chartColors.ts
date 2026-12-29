export function withAlpha(color: string, alpha: number): string {
  const value = color.trim();
  const hex = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(value)?.[1];
  if (!hex) return value;
  const full = hex.length === 3
    ? hex.split('').map((char) => char + char).join('')
    : hex;
  const r = Number.parseInt(full.slice(0, 2), 16);
  const g = Number.parseInt(full.slice(2, 4), 16);
  const b = Number.parseInt(full.slice(4, 6), 16);
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

/** Translucent ideal-band color derived from a chart line CSS variable. */
export function lineBandColor(cssVarName: string, isDark: boolean): string {
  const alpha = isDark ? 0.08 : 0.06;
  const color = getComputedStyle(document.documentElement)
    .getPropertyValue(cssVarName)
    .trim();
  return withAlpha(color || '#6b7280', alpha);
}
