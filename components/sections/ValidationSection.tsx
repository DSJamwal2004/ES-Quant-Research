import { Container } from "@/components/layout/Container";
import { InstrumentPanel } from "@/components/ui/InstrumentPanel";
import { MetricStat } from "@/components/ui/MetricStat";
import { Reveal } from "@/components/motion/Reveal";
import { getValidationResults, formatPct, formatPctPlain, formatRatio } from "@/lib/data";

export function ValidationSection() {
  const data = getValidationResults();
  const vm = data.validation_metrics;
  const ci = data.bootstrap_uncertainty_95pct_ci;

  return (
    <section id="validation" className="border-t border-hairline py-24 md:py-32">
      <Container>
        <Reveal>
          <p className="font-mono-tab text-xs uppercase tracking-[0.2em] text-signal-cyan mb-3">
            Stage 04 &middot; Validation &middot; 2023&ndash;2024
          </p>
          <h2 className="font-display text-3xl md:text-5xl font-semibold mb-4">
            The meta-model earns its place before the holdout ever opens.
          </h2>
          <p className="max-w-2xl text-paper-dim mb-12">
            On a held-out window the model never trained on, the Random Forest filtered{" "}
            {vm.candidate_trades} candidate breakouts down to {vm.selected_trades}.
          </p>
        </Reveal>

        <div className="grid grid-cols-2 gap-8 md:grid-cols-4 mb-12">
          <MetricStat value={`${vm.candidate_trades} \u2192 ${vm.selected_trades}`} label="Candidates to selected" />
          <MetricStat value={formatPctPlain(vm.base_friction.win_rate)} label="Win rate" tone="positive" />
          <MetricStat value={formatRatio(vm.base_friction.profit_factor)} label="Profit factor" tone="positive" />
          <MetricStat value={formatPct(vm.base_friction.cumulative_return)} label="Cumulative return" tone="positive" />
        </div>

        <Reveal>
          <InstrumentPanel label="Bootstrap uncertainty" title="95% CI &middot; 15 selected trades">
            <div className="grid gap-6 sm:grid-cols-3 font-mono-tab text-sm">
              <div>
                <div className="text-paper-dim text-xs uppercase tracking-wide mb-1">Win rate</div>
                <div>{formatPctPlain(ci.win_rate[0])} &ndash; {formatPctPlain(ci.win_rate[1])}</div>
              </div>
              <div>
                <div className="text-paper-dim text-xs uppercase tracking-wide mb-1">Cumulative return</div>
                <div>{formatPct(ci.cumulative_return[0])} &ndash; {formatPct(ci.cumulative_return[1])}</div>
              </div>
              <div>
                <div className="text-paper-dim text-xs uppercase tracking-wide mb-1">Sharpe ratio</div>
                <div>{formatRatio(ci.sharpe_ratio[0])} &ndash; {formatRatio(ci.sharpe_ratio[1])}</div>
              </div>
            </div>
            <p className="text-xs text-paper-dim mt-4">
              Wide intervals at 15 trades are reported deliberately, not smoothed over.
            </p>
          </InstrumentPanel>
        </Reveal>
      </Container>
    </section>
  );
}
