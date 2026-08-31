export interface FeatureRange {
  min: number;
  max: number;
}

interface FeatureBarsProps {
  features: Record<string, number | null>;
  ranges: Record<string, FeatureRange>;
}

const FEATURE_LABELS: Record<string, string> = {
  return_1d: "1d return",
  return_5d: "5d return",
  return_20d: "20d return",
  dist_sma_20: "Dist. from 20d mean",
  dist_sma_50: "Dist. from 50d mean",
  bb_pct_b: "Bollinger %B",
  bb_bandwidth: "Bollinger bandwidth",
  rsi_14: "RSI (14)",
  macd_hist: "MACD histogram",
  vol_realized_20d: "Realized vol (20d)",
  vol_ewma_annualized: "EWMA vol (ann.)",
  natr_14: "Normalized ATR (14)",
  vol_ratio_20: "Volume ratio (20d)",
};

/** Position of `value` within [min, max] as a 0-100 percentage, clamped. */
function pct(value: number, range: FeatureRange): number {
  if (range.max === range.min) return 50;
  const p = ((value - range.min) / (range.max - range.min)) * 100;
  return Math.max(0, Math.min(100, p));
}

/**
 * The 13 frozen Tier-A features the model actually saw for one candidate,
 * each plotted as a marker within the range observed across every displayed
 * candidate — so "high" or "low" is relative to real data, never invented.
 */
export function FeatureBars({ features, ranges }: FeatureBarsProps) {
  const order = Object.keys(FEATURE_LABELS).filter((k) => k in features);

  return (
    <div className="flex flex-col gap-3">
      {order.map((key) => {
        const value = features[key];
        const range = ranges[key];
        if (value === null || value === undefined || !range) {
          return (
            <div key={key} className="flex items-center gap-3 text-xs">
              <span className="w-36 shrink-0 text-paper-dim">{FEATURE_LABELS[key]}</span>
              <span className="text-paper-dim/60 font-mono-tab">n/a</span>
            </div>
          );
        }
        const markerPct = pct(value, range);
        return (
          <div key={key} className="flex items-center gap-3">
            <span className="w-36 shrink-0 text-xs text-paper-dim">{FEATURE_LABELS[key]}</span>
            <div className="relative h-1.5 flex-1 rounded-full bg-panel-raised">
              <div
                className="absolute top-1/2 h-2.5 w-2.5 -translate-y-1/2 -translate-x-1/2 rounded-full bg-signal-cyan transition-[left] duration-500 motion-reduce:transition-none"
                style={{ left: `${markerPct}%` }}
              />
            </div>
            <span className="w-16 shrink-0 text-right font-mono-tab text-xs text-paper">
              {value.toFixed(3)}
            </span>
          </div>
        );
      })}
    </div>
  );
}
