import { Container } from "@/components/layout/Container";
import { InstrumentPanel } from "@/components/ui/InstrumentPanel";
import { MetricStat } from "@/components/ui/MetricStat";
import { Reveal } from "@/components/motion/Reveal";
import { getStressTestResults, getFrictionStress, formatPctPlain, formatUsd } from "@/lib/data";

export function StressTesting() {
  const stress = getStressTestResults();
  const friction = getFrictionStress();
  const mc = stress.monte_carlo_drawdowns.monte_carlo_1000_reshuffles;
  const frictionEntries = Object.entries(friction);

  return (
    <section id="stress-testing" className="border-t border-hairline py-24 md:py-32 bg-panel/40">
      <Container>
        <Reveal>
          <p className="font-mono-tab text-xs uppercase tracking-[0.2em] text-signal-cyan mb-3">
            Stage 04 &middot; Stress Testing
          </p>
          <h2 className="font-display text-3xl md:text-5xl font-semibold mb-4">
            Robustness, checked from several directions.
          </h2>
          <p className="max-w-2xl text-paper-dim mb-12">
            Monte Carlo reshuffles of the {stress.monte_carlo_drawdowns.validation_trades_count} validation
            trades, market-regime breakdowns, and rising transaction-cost scenarios &mdash; all run before
            the holdout was opened.
          </p>
        </Reveal>

        <div className="grid gap-6 md:grid-cols-2">
          <Reveal>
            <InstrumentPanel label="Monte Carlo" title="1,000 reshuffles">
              <div className="grid grid-cols-3 gap-4">
                <MetricStat value={formatPctPlain(mc.drawdown_median)} label="Median DD" />
                <MetricStat value={formatPctPlain(mc.drawdown_95th_percentile)} label="95th pct." />
                <MetricStat value={formatPctPlain(mc.drawdown_worst_case)} label="Worst case" />
              </div>
              <p className="text-xs text-paper-dim mt-4">
                Median {mc.max_consecutive_losses_median} consecutive losses; the worst simulated
                run was {mc.max_consecutive_losses_worst}.
              </p>
            </InstrumentPanel>
          </Reveal>

          <Reveal delay={0.1}>
            <InstrumentPanel label="Cost stress" title="Validation-period sample, rising friction">
              <ul className="flex flex-col gap-2">
                {frictionEntries.map(([scenario, s]) => (
                  <li key={scenario} className="flex items-center justify-between font-mono-tab text-xs gap-2">
                    <span className="text-paper-dim truncate">{formatUsd(s.friction_cost_usd)}/trade</span>
                    <span>{formatPctPlain(s.performance.win_rate)} WR</span>
                    <span>{s.performance.profit_factor.toFixed(2)} PF</span>
                  </li>
                ))}
              </ul>
              <p className="text-xs text-paper-dim mt-4">
                Profitable at every friction level tested on this sample, from half-tick to
                three-tick slippage.
              </p>
            </InstrumentPanel>
          </Reveal>
        </div>
      </Container>
    </section>
  );
}
