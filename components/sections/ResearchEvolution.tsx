import { Container } from "@/components/layout/Container";
import { InstrumentPanel } from "@/components/ui/InstrumentPanel";
import { Reveal } from "@/components/motion/Reveal";
import { getResearchHistory, getHoldoutResults, formatPct, formatPctPlain, formatRatio } from "@/lib/data";

const STAGE_DOT: Record<string, string> = {
  "Stage 3A-3D": "border-signal-rust bg-signal-rust",
  "Stage 4A & 4A.5": "border-signal-sage bg-signal-sage",
  "Stage 5": "border-signal-amber bg-signal-amber",
};

export function ResearchEvolution() {
  const { stages } = getResearchHistory();
  const holdout = getHoldoutResults();
  const p1 = holdout.comparative_systems.protocol1_bollinger.performance;
  const p2 = holdout.comparative_systems.protocol2_donchian_baseline.performance;

  const rows = [
    { label: "Win rate", p1: formatPctPlain(p1.win_rate), p2: formatPctPlain(p2.win_rate) },
    { label: "Net return", p1: formatPct(p1.cumulative_return), p2: formatPct(p2.cumulative_return) },
    { label: "Max drawdown", p1: formatPctPlain(p1.max_drawdown), p2: formatPctPlain(p2.max_drawdown) },
    { label: "Sharpe ratio", p1: formatRatio(p1.sharpe_ratio), p2: formatRatio(p2.sharpe_ratio) },
  ];

  return (
    <section id="research-evolution" className="border-t border-hairline py-24 md:py-32">
      <Container>
        <Reveal>
          <p className="font-mono-tab text-xs uppercase tracking-[0.2em] text-signal-cyan mb-3">
            Stage 01 &middot; Research Evolution
          </p>
          <h2 className="font-display text-3xl md:text-5xl font-semibold mb-4">
            The first hypothesis was wrong.
          </h2>
          <p className="max-w-2xl text-paper-dim mb-16">
            Eight stages, one falsified strategy, one frozen replacement. Nothing below is
            reordered or softened after the fact.
          </p>
        </Reveal>

        <ol className="relative border-l border-hairline pl-8 flex flex-col gap-10 mb-16">
          {stages.map((s) => {
            const dotClass = STAGE_DOT[s.stage] ?? "border-paper-dim bg-ink";
            return (
              <Reveal key={s.stage}>
                <li className="relative">
                  <span
                    className={`absolute -left-[2.28rem] top-1.5 h-3 w-3 rounded-full border-2 ${dotClass}`}
                    aria-hidden="true"
                  />
                  <p className="font-mono-tab text-xs text-paper-dim uppercase tracking-wide mb-1">
                    {s.stage}
                  </p>
                  <h3 className="font-semibold text-paper mb-2">{s.title}</h3>
                  <p className="text-sm text-paper-dim leading-relaxed max-w-2xl">{s.milestone}</p>
                  {s.provenance_note && (
                    <p className="mt-3 max-w-2xl text-xs text-signal-amber/90 leading-relaxed border-l-2 border-signal-amber/40 pl-3">
                      {s.provenance_note}
                    </p>
                  )}
                </li>
              </Reveal>
            );
          })}
        </ol>

        <Reveal>
          <InstrumentPanel label="Protocol 1.0 vs. Protocol 2.0" title="Same final holdout, 415 sessions">
            <div className="grid grid-cols-3 gap-2 text-sm">
              <div className="text-paper-dim text-xs uppercase tracking-wide">Metric</div>
              <div className="text-signal-rust text-xs uppercase tracking-wide text-right">Protocol 1.0</div>
              <div className="text-signal-sage text-xs uppercase tracking-wide text-right">Protocol 2.0</div>
              {rows.map((r) => (
                <div key={r.label} className="contents">
                  <div className="py-2 border-t border-hairline">{r.label}</div>
                  <div className="py-2 border-t border-hairline text-right font-mono-tab text-signal-rust">{r.p1}</div>
                  <div className="py-2 border-t border-hairline text-right font-mono-tab">{r.p2}</div>
                </div>
              ))}
            </div>
            <p className="text-xs text-paper-dim mt-4">
              Both rows are the unfiltered baseline strategies on the final holdout &mdash;
              before meta-labeling is applied to Protocol 2.0.
            </p>
          </InstrumentPanel>
        </Reveal>
      </Container>
    </section>
  );
}
