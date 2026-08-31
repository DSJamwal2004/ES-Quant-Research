import { Container } from "@/components/layout/Container";
import { InstrumentPanel } from "@/components/ui/InstrumentPanel";
import { Reveal } from "@/components/motion/Reveal";
import { getHoldoutResults, formatPct, formatPctPlain, formatRatio } from "@/lib/data";

export function WhatMLAdded() {
  const { comparative_systems } = getHoldoutResults();
  const baseline = comparative_systems.protocol2_donchian_baseline;
  const meta = comparative_systems.protocol2_random_forest_meta_model;

  const rows = [
    {
      label: "Trades taken",
      baseline: `${baseline.trades}`,
      meta: `${meta.trades_selected} of ${meta.trades_candidate}`,
    },
    {
      label: "Win rate",
      baseline: formatPctPlain(baseline.performance.win_rate),
      meta: formatPctPlain(meta.base_friction.win_rate),
    },
    {
      label: "Profit factor",
      baseline: formatRatio(baseline.performance.profit_factor),
      meta: formatRatio(meta.base_friction.profit_factor),
    },
    {
      label: "Net return",
      baseline: formatPct(baseline.performance.cumulative_return),
      meta: formatPct(meta.base_friction.cumulative_return),
    },
    {
      label: "Max drawdown",
      baseline: formatPctPlain(baseline.performance.max_drawdown),
      meta: formatPctPlain(meta.base_friction.max_drawdown),
    },
  ];

  return (
    <section id="what-ml-added" className="border-t border-hairline py-24 md:py-32">
      <Container>
        <Reveal>
          <p className="font-mono-tab text-xs uppercase tracking-[0.2em] text-signal-cyan mb-3">
            Stage 05 &middot; What ML Actually Added
          </p>
          <h2 className="font-display text-3xl md:text-5xl font-semibold mb-4">
            Same {baseline.trades} candidate breakouts. Two different outcomes.
          </h2>
          <p className="max-w-2xl text-paper-dim mb-12">
            The meta-model doesn&rsquo;t predict price &mdash; it decides which of the primary
            strategy&rsquo;s own signals to trust. On the final holdout, that filtering is the
            entire story.
          </p>
        </Reveal>

        <Reveal>
          <InstrumentPanel label="Baseline vs. meta-labeled" title="Final holdout, base friction">
            <div className="grid grid-cols-3 gap-2 text-sm">
              <div className="text-paper-dim text-xs uppercase tracking-wide">Metric</div>
              <div className="text-paper-dim text-xs uppercase tracking-wide text-right">Donchian baseline</div>
              <div className="text-signal-cyan text-xs uppercase tracking-wide text-right">+ RF meta-label</div>
              {rows.map((r) => (
                <div key={r.label} className="contents">
                  <div className="py-2 border-t border-hairline">{r.label}</div>
                  <div className="py-2 border-t border-hairline font-mono-tab text-right text-paper-dim">{r.baseline}</div>
                  <div className="py-2 border-t border-hairline font-mono-tab text-right">{r.meta}</div>
                </div>
              ))}
            </div>
            <p className="text-xs text-paper-dim mt-4">
              Filtering out {baseline.trades - meta.trades_selected} of {baseline.trades} candidates
              avoided the baseline&rsquo;s drawdown entirely &mdash; but also left only{" "}
              {meta.trades_selected} trades to judge the result by.
            </p>
          </InstrumentPanel>
        </Reveal>
      </Container>
    </section>
  );
}
