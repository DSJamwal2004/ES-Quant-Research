"use client";

import { useMemo, useState } from "react";
import { Container } from "@/components/layout/Container";
import { InstrumentPanel } from "@/components/ui/InstrumentPanel";
import { Reveal } from "@/components/motion/Reveal";
import {
  getStrategyResults,
  getModelMetadata,
  getCandidateExplorer,
  formatPctPlain,
  formatRatio,
  formatPct,
} from "@/lib/data";

const TIMELINE_START = new Date("2020-01-01").getTime();
const TIMELINE_END = new Date("2026-08-25").getTime();
const VALIDATION_START = new Date("2023-01-01").getTime();
const VALIDATION_END = new Date("2024-12-31").getTime();

function timePct(dateStr: string): number {
  const t = new Date(dateStr).getTime();
  return ((t - TIMELINE_START) / (TIMELINE_END - TIMELINE_START)) * 100;
}

export function StrategyExplorer() {
  const strategy = getStrategyResults();
  const model = getModelMetadata();
  const explorer = getCandidateExplorer();
  const entries = Object.entries(strategy);

  const [selectedLookback, setSelectedLookback] = useState<number>(model.primary_strategy.lookback);
  const [selectedCandidateId, setSelectedCandidateId] = useState<string | null>(null);

  const selectedEntry = useMemo(() => {
    const match = entries.find(([key]) => Number(key.replace("lookback_", "").replace("d", "")) === selectedLookback);
    return match?.[1];
  }, [entries, selectedLookback]);

  const selectedCandidate = useMemo(
    () => explorer.candidates.find((c) => c.id === selectedCandidateId) ?? null,
    [explorer, selectedCandidateId]
  );

  const validationPct = {
    start: ((VALIDATION_START - TIMELINE_START) / (TIMELINE_END - TIMELINE_START)) * 100,
    end: ((VALIDATION_END - TIMELINE_START) / (TIMELINE_END - TIMELINE_START)) * 100,
  };

  return (
    <section id="strategy" className="border-t border-hairline py-24 md:py-32">
      <Container>
        <Reveal>
          <p className="font-mono-tab text-xs uppercase tracking-[0.2em] text-signal-cyan mb-3">
            Stage 02 &middot; Strategy
          </p>
          <h2 className="font-display text-3xl md:text-5xl font-semibold mb-4">
            {model.primary_strategy.name}
          </h2>
          <p className="max-w-2xl text-paper-dim mb-12">
            Decision at <span className="font-mono-tab text-paper">{model.primary_strategy.decision}</span>,
            entry at <span className="font-mono-tab text-paper">{model.primary_strategy.entry}</span>. A close
            beyond the prior {model.primary_strategy.lookback}-day high or low is the only signal &mdash;
            everything downstream decides whether to act on it.
          </p>
        </Reveal>

        {/* --- Strategy Lab: interactive lookback selector ------------------ */}
        <Reveal>
          <p className="font-mono-tab text-xs uppercase tracking-[0.2em] text-signal-sage mb-3">
            Strategy Lab
          </p>
          <InstrumentPanel label="Lookback sensitivity" title="Train+Dev, standalone strategy — click a row">
            <div className="grid grid-cols-5 gap-2 text-sm" role="table">
              <div className="text-paper-dim text-xs uppercase tracking-wide">Lookback</div>
              <div className="text-paper-dim text-xs uppercase tracking-wide text-right">Trades</div>
              <div className="text-paper-dim text-xs uppercase tracking-wide text-right">Win rate</div>
              <div className="text-paper-dim text-xs uppercase tracking-wide text-right">Profit factor</div>
              <div className="text-paper-dim text-xs uppercase tracking-wide text-right">Return</div>
              {entries.map(([key, r]) => {
                const days = Number(key.replace("lookback_", "").replace("d", ""));
                const isFrozen = days === model.primary_strategy.lookback;
                const isSelected = days === selectedLookback;
                return (
                  <button
                    key={key}
                    onClick={() => setSelectedLookback(days)}
                    aria-pressed={isSelected}
                    className="contents text-left cursor-pointer group"
                  >
                    <div
                      className={`py-2 border-t border-hairline font-mono-tab flex items-center gap-2 ${
                        isSelected ? "text-paper" : "text-paper-dim group-hover:text-paper"
                      } ${isFrozen ? "text-signal-cyan" : ""}`}
                    >
                      {isSelected && <span className="h-1.5 w-1.5 rounded-full bg-signal-cyan shrink-0" aria-hidden="true" />}
                      {days}d{isFrozen ? " (frozen)" : ""}
                    </div>
                    <div className={`py-2 border-t border-hairline text-right font-mono-tab ${isSelected ? "text-paper" : "text-paper-dim group-hover:text-paper"}`}>{r.trades}</div>
                    <div className={`py-2 border-t border-hairline text-right font-mono-tab ${isSelected ? "text-paper" : "text-paper-dim group-hover:text-paper"}`}>{formatPctPlain(r.performance.win_rate)}</div>
                    <div className={`py-2 border-t border-hairline text-right font-mono-tab ${isSelected ? "text-paper" : "text-paper-dim group-hover:text-paper"}`}>{formatRatio(r.performance.profit_factor)}</div>
                    <div className={`py-2 border-t border-hairline text-right font-mono-tab ${isSelected ? "text-paper" : "text-paper-dim group-hover:text-paper"}`}>{formatPct(r.performance.cumulative_return)}</div>
                  </button>
                );
              })}
            </div>
            <p className="text-xs text-paper-dim mt-4">
              Results hold up across every lookback the published artifact reports (15&ndash;30 days)
              &mdash; and the frozen 20-day setting is not even the strongest cell here, which is the
              point: it was not chosen by picking the best backtest.
            </p>
          </InstrumentPanel>
        </Reveal>

        {selectedEntry && (
          <Reveal>
            <div className="mt-4 instrument-panel p-5">
              {selectedLookback === model.primary_strategy.lookback ? (
                <p className="text-sm text-paper">
                  <span className="font-mono-tab text-signal-cyan">20d is the frozen Protocol 2.0 setting.</span>{" "}
                  Every other number on this page downstream of the strategy signal &mdash; features, the
                  meta-model, sizing, the final holdout &mdash; is built on breakouts identified this way.
                </p>
              ) : (
                <p className="text-sm text-paper-dim">
                  <span className="font-mono-tab text-signal-amber">Counterfactual, {selectedLookback}d:</span>{" "}
                  this is what Train+Dev looked like with a different lookback. It was never taken further
                  &mdash; no features, model, or holdout were ever built on it. Shown only to demonstrate
                  that 20d wasn&rsquo;t cherry-picked as the best-performing cell.
                </p>
              )}
            </div>
          </Reveal>
        )}

        {/* --- Real signal timeline (frozen 20d system only) ---------------- */}
        <Reveal>
          <div className="mt-16">
            <p className="font-mono-tab text-xs uppercase tracking-[0.1em] text-paper-dim mb-1">
              Every real 20-day breakout, Development + Final Holdout
            </p>
            <p className="text-xs text-paper-dim mb-6">
              {explorer.candidates.length} actual signals from the frozen strategy, plotted by date.
              Filled = taken by the meta-model, hollow = rejected. Click one for detail.
            </p>
            <div className="instrument-panel p-6">
              <div className="relative h-16">
                <div className="absolute inset-x-0 top-1/2 h-px bg-hairline" aria-hidden="true" />
                <div
                  className="absolute top-0 bottom-0 bg-signal-amber/[0.06] border-x border-dashed border-signal-amber/25 flex items-start justify-center"
                  style={{ left: `${validationPct.start}%`, width: `${validationPct.end - validationPct.start}%` }}
                >
                  <span className="font-mono-tab text-[9px] text-signal-amber/70 uppercase tracking-wide mt-1 px-1 text-center leading-tight">
                    Validation
                    <br />
                    not shown here
                  </span>
                </div>
                {explorer.candidates.map((c) => (
                  <button
                    key={c.id}
                    onClick={() => setSelectedCandidateId(c.id)}
                    aria-label={`${c.signal_date}, ${c.side}, ${c.take_trade ? "taken" : "rejected"}, ${c.outcome_label === 1 ? "won" : "lost"}`}
                    className="absolute top-1/2 -translate-x-1/2 -translate-y-1/2 h-3 w-3 rounded-full border-2 transition-transform hover:scale-150"
                    style={{
                      left: `${timePct(c.signal_date)}%`,
                      borderColor: c.side === "long" ? "var(--color-signal-cyan)" : "var(--color-signal-amber)",
                      backgroundColor: c.take_trade
                        ? c.side === "long"
                          ? "var(--color-signal-cyan)"
                          : "var(--color-signal-amber)"
                        : "transparent",
                    }}
                  />
                ))}
              </div>
              <div className="flex justify-between font-mono-tab text-[10px] text-paper-dim mt-2">
                <span>2020</span>
                <span>2022</span>
                <span>2024</span>
                <span>2026</span>
              </div>
            </div>
            {selectedCandidate && (
              <p className="font-mono-tab text-xs text-paper-dim mt-3">
                {selectedCandidate.signal_date} &middot; {selectedCandidate.side.toUpperCase()} &middot;{" "}
                {selectedCandidate.take_trade ? "taken" : "rejected"} &middot;{" "}
                <span className={selectedCandidate.outcome_label === 1 ? "text-signal-sage" : "text-signal-rust"}>
                  {selectedCandidate.outcome_label === 1 ? "won" : "lost"}
                </span>{" "}
                &middot; P={selectedCandidate.predicted_probability.toFixed(3)} &middot;{" "}
                <a href="#meta-labeling" className="underline hover:text-paper">
                  inspect in Meta-Labeling Lab &rarr;
                </a>
              </p>
            )}
          </div>
        </Reveal>
      </Container>
    </section>
  );
}
