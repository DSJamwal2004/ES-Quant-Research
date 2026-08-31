import { Container } from "@/components/layout/Container";
import { InstrumentPanel } from "@/components/ui/InstrumentPanel";
import { MetricStat } from "@/components/ui/MetricStat";
import { Reveal } from "@/components/motion/Reveal";
import { getHoldoutResults, getHoldoutAccess, formatPct, formatPctPlain, formatRatio } from "@/lib/data";

export function FinalHoldout() {
  const holdout = getHoldoutResults();
  const access = getHoldoutAccess();
  const meta = holdout.comparative_systems.protocol2_random_forest_meta_model;
  const p1 = holdout.comparative_systems.protocol1_bollinger.performance;

  return (
    <section id="final-holdout" className="border-t border-hairline py-24 md:py-32 bg-panel-raised/40">
      <Container>
        <Reveal>
          <p className="font-mono-tab text-xs uppercase tracking-[0.2em] text-signal-amber mb-3">
            Stage 05 &middot; Final Holdout
          </p>
          <h2 className="font-display text-3xl md:text-5xl font-semibold mb-4">
            Then came the untouched test.
          </h2>
          <p className="max-w-2xl text-paper-dim mb-12">
            {holdout.holdout_metadata.period_start} &rarr; {holdout.holdout_metadata.period_end},{" "}
            {holdout.holdout_metadata.total_trading_sessions} trading sessions, read exactly once.
          </p>
        </Reveal>

        <Reveal>
          <div className="relative border border-signal-amber/25 rounded-md bg-ink p-6 md:p-12 mb-10 shadow-[0_0_40px_-20px_var(--color-signal-amber)]">
            <span className="absolute -top-2.5 left-6 bg-ink px-2 font-mono-tab text-[10px] uppercase tracking-[0.2em] text-signal-amber/80">
              Sealed &middot; read once
            </span>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-8 mb-8">
              <MetricStat value={String(meta.trades_candidate)} label="Candidate signals" />
              <MetricStat value={String(meta.trades_selected)} label="Trades selected" />
              <MetricStat value={formatPctPlain(meta.base_friction.win_rate)} label="Win rate" />
              <MetricStat value={formatRatio(meta.base_friction.profit_factor)} label="Profit factor" />
            </div>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-8 mb-8">
              <MetricStat value={formatPct(meta.base_friction.cumulative_return)} label="Net return, base" tone="caution" />
              <MetricStat value={formatPct(meta.conservative_friction.cumulative_return)} label="Net return, conservative" tone="caution" />
              <MetricStat value={formatPctPlain(meta.base_friction.max_drawdown)} label="Max drawdown" tone="positive" />
              <MetricStat value="Sealed" label="Status" />
            </div>
            <div className="border-t border-hairline pt-6 flex flex-col md:flex-row md:items-center md:justify-between gap-4">
              <span className="font-display text-2xl md:text-3xl font-semibold text-signal-amber">
                Category B &mdash; Inconclusive
              </span>
              <span className="font-mono-tab text-[11px] text-paper-dim break-all">
                results SHA-256 {access.results_sha256.slice(0, 16)}&hellip;
              </span>
            </div>
          </div>
        </Reveal>

        <Reveal>
          <InstrumentPanel label="Why inconclusive, not failed">
            <p className="text-sm text-paper-dim leading-relaxed">
              The final holdout contained only two executed trades &mdash; one long, one short,
              both in the same low-volatility, normal-yield-curve regime. That is too small a
              sample to establish a statistically reliable conclusion about the strategy&rsquo;s
              future profitability in either direction. What it does show: over the same 415
              sessions, Protocol 1.0&rsquo;s mean-reversion hypothesis lost {formatPct(p1.cumulative_return)}{" "}
              with a {formatPctPlain(p1.max_drawdown)} max drawdown, while Protocol 2.0&rsquo;s
              meta-labeled system produced {formatPct(meta.base_friction.cumulative_return)} with a{" "}
              {formatPctPlain(meta.base_friction.max_drawdown)} max drawdown.
            </p>
          </InstrumentPanel>
        </Reveal>
      </Container>
    </section>
  );
}
