import { Container } from "@/components/layout/Container";
import { Reveal } from "@/components/motion/Reveal";
import { getResearchHistory } from "@/lib/data";

const LEARNINGS = [
  "Mean reversion (Protocol 1.0) was not robust on daily ES futures \u2014 the hypothesis was rejected, not patched.",
  "A 20-day Donchian trend breakout provided a stronger, standalone-positive base strategy.",
  "Meta-labeling improved trade selection on validation: fewer trades, higher win rate, positive risk-adjusted return.",
  "The final holdout produced only two trades \u2014 too small a sample to prove or disprove future profitability.",
  "The research process itself \u2014 the falsified hypothesis, the frozen protocol, the sealed holdout \u2014 is the primary result.",
];

const LIMITATIONS = [
  "Only 2 executed trades in the final holdout.",
  "Daily-bar granularity; no intraday signal.",
  "ES is the sole primary market studied.",
  "The research period is historical and frozen; there is no live execution.",
  "Several ratio-based statistics (profit factor, Sortino) are undefined or unstable at very low trade counts, and are flagged rather than smoothed over throughout this site.",
  "Past performance, in any part of this study, does not guarantee future results.",
];

export function Conclusions() {
  const { stages } = getResearchHistory();
  const finalStage = stages[stages.length - 1];

  return (
    <section id="conclusions" className="border-t border-hairline py-24 md:py-32">
      <Container>
        <Reveal>
          <p className="font-mono-tab text-xs uppercase tracking-[0.2em] text-signal-cyan mb-3">
            Stage 05 &middot; Conclusions
          </p>
          <h2 className="font-display text-3xl md:text-5xl font-semibold mb-8">
            What the research actually showed.
          </h2>
        </Reveal>

        <Reveal>
          <div className="instrument-panel p-6 mb-16">
            <p className="text-sm text-paper-dim leading-relaxed">
              This research is not only something to read. Three parts of it are available to
              inspect directly:{" "}
              <a href="#meta-labeling" className="text-signal-sage hover:text-paper transition-colors">
                Meta-Labeling Lab
              </a>{" "}
              for what the model decided and why,{" "}
              <a href="#meta-labeling" className="text-signal-sage hover:text-paper transition-colors">
                Trade Replay
              </a>{" "}
              for how one candidate evolved tick by tick, and{" "}
              <a href="#risk" className="text-signal-sage hover:text-paper transition-colors">
                Risk Simulator
              </a>{" "}
              for how a decision becomes an executable position. What follows is what all of that
              &mdash; read or explored &mdash; actually demonstrated.
            </p>
          </div>
        </Reveal>

        <div className="grid gap-8 md:grid-cols-2 mb-16">
          {LEARNINGS.map((text, i) => (
            <Reveal key={text} delay={i * 0.05}>
              <div className="flex gap-4">
                <span className="font-mono-tab text-signal-cyan text-sm pt-1">
                  {String(i + 1).padStart(2, "0")}
                </span>
                <p className="text-paper-dim text-sm leading-relaxed">{text}</p>
              </div>
            </Reveal>
          ))}
        </div>

        <Reveal>
          <div className="border-t border-hairline pt-10">
            <h3 className="font-display text-xl md:text-2xl font-semibold mb-6 text-signal-amber">
              Limitations, stated plainly
            </h3>
            <ul className="grid gap-3 md:grid-cols-2 max-w-4xl">
              {LIMITATIONS.map((l) => (
                <li key={l} className="text-sm text-paper-dim flex gap-3">
                  <span className="text-signal-amber" aria-hidden="true">&middot;</span>
                  <span>{l}</span>
                </li>
              ))}
            </ul>
            {finalStage && (
              <p className="text-xs text-paper-dim mt-8 font-mono-tab">{finalStage.milestone}</p>
            )}
          </div>
        </Reveal>
      </Container>
    </section>
  );
}
