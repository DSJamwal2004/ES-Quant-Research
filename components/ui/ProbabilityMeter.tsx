interface ProbabilityMeterProps {
  probability: number;
  threshold: number;
  decision: boolean;
}

/**
 * A single horizontal track from 0 to 1. The frozen threshold is a fixed
 * tick mark, never a draggable control — this visualizes where a real
 * probability landed relative to the frozen decision rule, it does not let
 * anyone move the rule itself.
 */
export function ProbabilityMeter({ probability, threshold, decision }: ProbabilityMeterProps) {
  const fillPct = Math.max(0, Math.min(100, probability * 100));
  const thresholdPct = threshold * 100;
  const fillTone = decision ? "bg-signal-sage" : "bg-signal-rust";

  return (
    <div>
      <div className="flex items-baseline justify-between mb-2">
        <span className="font-mono-tab text-[11px] uppercase tracking-[0.1em] text-paper-dim">
          P(success)
        </span>
        <span className={`font-mono-tab text-xl font-semibold ${decision ? "text-signal-sage" : "text-signal-rust"}`}>
          {probability.toFixed(3)}
        </span>
      </div>
      <div className="relative h-3 rounded-full bg-panel-raised border border-hairline overflow-visible">
        <div
          className={`absolute inset-y-0 left-0 rounded-full ${fillTone} transition-[width] duration-500 motion-reduce:transition-none`}
          style={{ width: `${fillPct}%` }}
        />
        <div
          className="absolute -top-1.5 -bottom-1.5 w-[2px] bg-paper"
          style={{ left: `${thresholdPct}%` }}
          aria-hidden="true"
        />
      </div>
      <div className="relative mt-1 h-4 text-[10px] font-mono-tab text-paper-dim">
        <span className="absolute -translate-x-1/2" style={{ left: `${thresholdPct}%` }}>
          &tau;={threshold.toFixed(2)} frozen
        </span>
      </div>
    </div>
  );
}
