/** Formatting for research metrics. `null` always renders as an explicit "n/a". */

export const NA = "n/a";

export function pct(x: number | null | undefined, digits = 2): string {
  return x == null || !Number.isFinite(x) ? NA : `${(x * 100).toFixed(digits)}%`;
}

export function signedPct(x: number | null | undefined, digits = 2): string {
  if (x == null || !Number.isFinite(x)) return NA;
  return `${x >= 0 ? "+" : ""}${(x * 100).toFixed(digits)}%`;
}

export function num(x: number | null | undefined, digits = 2): string {
  return x == null || !Number.isFinite(x) ? NA : x.toFixed(digits);
}

export function usd(x: number | null | undefined, digits = 0): string {
  if (x == null || !Number.isFinite(x)) return NA;
  return x.toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: digits, minimumFractionDigits: digits });
}

export function compactUsd(x: number): string {
  return x.toLocaleString("en-US", { style: "currency", currency: "USD", notation: "compact", maximumFractionDigits: 1 });
}

export function shortHash(h: string | null | undefined, n = 10): string {
  return h ? h.slice(0, n) : NA;
}

export function when(iso: string): string {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" });
}
