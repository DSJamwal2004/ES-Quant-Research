interface MetricStatProps {
  value: string;
  label: string;
  tone?: "neutral" | "positive" | "negative" | "caution";
  size?: "md" | "lg";
}

const toneClass: Record<NonNullable<MetricStatProps["tone"]>, string> = {
  neutral: "text-paper",
  positive: "text-signal-sage",
  negative: "text-signal-rust",
  caution: "text-signal-amber",
};

/** A single big tabular-numeral statistic with a label — the site's core
 * unit for surfacing a research figure (e.g. "-0.25% / FINAL HOLDOUT RETURN"). */
export function MetricStat({ value, label, tone = "neutral", size = "md" }: MetricStatProps) {
  return (
    <div>
      <div
        className={`font-mono-tab font-semibold leading-none ${toneClass[tone]} ${
          size === "lg" ? "text-4xl md:text-5xl" : "text-2xl md:text-3xl"
        }`}
      >
        {value}
      </div>
      <div className="mt-2 text-xs uppercase tracking-[0.1em] text-paper-dim">{label}</div>
    </div>
  );
}
