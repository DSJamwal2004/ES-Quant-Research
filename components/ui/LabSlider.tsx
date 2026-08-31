interface LabSliderProps {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  onChange: (value: number) => void;
  format: (value: number) => string;
  /** Optional real-data hint shown under the track, e.g. "real range across 74 verified trades". */
  rangeHint?: string;
}

/**
 * A single labeled range input. Bounds are always passed in by the caller
 * from a real observed range (see FeatureBars for the same principle
 * applied to a static display) rather than defaulting to something
 * arbitrary — this component never invents its own min/max.
 */
export function LabSlider({ label, value, min, max, step, onChange, format, rangeHint }: LabSliderProps) {
  return (
    <div>
      <div className="flex items-baseline justify-between mb-1.5">
        <span className="font-mono-tab text-[11px] uppercase tracking-[0.08em] text-paper-dim">{label}</span>
        <span className="font-mono-tab text-sm text-paper">{format(value)}</span>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full accent-[var(--color-signal-cyan)]"
        aria-label={label}
      />
      {rangeHint && <p className="text-[10px] text-paper-dim/70 mt-1">{rangeHint}</p>}
    </div>
  );
}
