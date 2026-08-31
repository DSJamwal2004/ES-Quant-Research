"use client";

import { useMemo, useRef, useState } from "react";
import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { Container } from "@/components/layout/Container";
import { InstrumentPanel } from "@/components/ui/InstrumentPanel";
import { Reveal } from "@/components/motion/Reveal";
import { ProbabilityMeter } from "@/components/ui/ProbabilityMeter";
import { FeatureBars, type FeatureRange } from "@/components/ui/FeatureBars";
import { ReplayChart } from "@/components/ui/ReplayChart";
import { getModelMetadata, getValidationResults, getCandidateExplorer, getTradeReplay } from "@/lib/data";
import { prefersReducedMotion } from "@/lib/motion";
import { useCandidateBridge } from "@/lib/candidate-bridge";

const STEPS = [
  { title: "Breakout signal", detail: "20-day Donchian channel breaks" },
  { title: "Candidate trade", detail: "Primary strategy proposes entry" },
  { title: "13 Tier-A features", detail: "Point-in-time technical state" },
  { title: "Random Forest", detail: "100 trees, depth 3, min leaf 5" },
  { title: "P(success) \u2265 0.50?", detail: "Frozen decision threshold" },
];

type Partition = "final_holdout" | "development";
type DecisionFilter = "all" | "taken" | "rejected";

const PARTITION_LABEL: Record<Partition, string> = {
  final_holdout: "Final Holdout \u00b7 2025\u20132026",
  development: "Development \u00b7 2020\u20132022",
};

export function MetaLabeling() {
  const model = getModelMetadata();
  const validation = getValidationResults();
  const explorer = getCandidateExplorer();
  const replay = getTradeReplay();
  const { requestCandidate } = useCandidateBridge();

  const pipelineRef = useRef<HTMLDivElement | null>(null);
  const detailRef = useRef<HTMLDivElement | null>(null);

  const [partition, setPartition] = useState<Partition>("final_holdout");
  const [decisionFilter, setDecisionFilter] = useState<DecisionFilter>("all");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [view, setView] = useState<"snapshot" | "replay">("snapshot");

  const candidatesInPartition = useMemo(
    () => explorer.candidates.filter((c) => c.partition === partition),
    [explorer, partition]
  );

  const filteredCandidates = useMemo(() => {
    if (decisionFilter === "all") return candidatesInPartition;
    return candidatesInPartition.filter((c) => (decisionFilter === "taken" ? c.take_trade : !c.take_trade));
  }, [candidatesInPartition, decisionFilter]);

  const selected = useMemo(
    () => candidatesInPartition.find((c) => c.id === selectedId) ?? candidatesInPartition[0] ?? null,
    [candidatesInPartition, selectedId]
  );

  // Real observed range per feature, across every displayed candidate (both
  // partitions) — so a bar's position is always relative to real data.
  const ranges = useMemo(() => {
    const r: Record<string, FeatureRange> = {};
    const keys = Object.keys(explorer.candidates[0]?.features ?? {});
    for (const k of keys) {
      const vals = explorer.candidates
        .map((c) => c.features[k])
        .filter((v): v is number => v !== null && v !== undefined);
      r[k] = { min: Math.min(...vals), max: Math.max(...vals) };
    }
    return r;
  }, [explorer]);

  const aggregate = useMemo(() => {
    const taken = candidatesInPartition.filter((c) => c.take_trade);
    const wins = taken.filter((c) => c.outcome_label === 1).length;
    return {
      n: candidatesInPartition.length,
      taken: taken.length,
      winRate: taken.length ? wins / taken.length : null,
    };
  }, [candidatesInPartition]);

  useGSAP(
    () => {
      if (prefersReducedMotion() || !pipelineRef.current) return;
      const items = pipelineRef.current.querySelectorAll("[data-pipeline-step]");
      gsap.fromTo(
        items,
        { opacity: 0, y: 16 },
        {
          opacity: 1,
          y: 0,
          duration: 0.6,
          stagger: 0.12,
          ease: "power2.out",
          scrollTrigger: { trigger: pipelineRef.current, start: "top 75%" },
        }
      );
    },
    { scope: pipelineRef }
  );

  // Causal motion: the detail panel visibly resettles every time the
  // selected candidate changes, so a click reads as "new evidence in."
  useGSAP(
    () => {
      if (prefersReducedMotion() || !detailRef.current) return;
      gsap.fromTo(
        detailRef.current,
        { opacity: 0.3, y: 6 },
        { opacity: 1, y: 0, duration: 0.4, ease: "power2.out" }
      );
    },
    { dependencies: [selected?.id], scope: detailRef }
  );

  const rejected = validation.validation_metrics.candidate_trades - validation.validation_metrics.selected_trades;

  if (!selected) return null;

  return (
    <section id="meta-labeling" className="border-t border-hairline py-24 md:py-32 bg-panel/40">
      <Container>
        <Reveal>
          <p className="font-mono-tab text-xs uppercase tracking-[0.2em] text-signal-cyan mb-3">
            Stage 03 &middot; Meta-Labeling
          </p>
          <h2 className="font-display text-3xl md:text-5xl font-semibold mb-4">
            ML doesn&rsquo;t predict direction. It decides whether to trust the signal.
          </h2>
          <p className="max-w-2xl text-paper-dim mb-16">
            Every candidate breakout still comes from the Donchian strategy alone. The Random
            Forest only ever answers one question: take this specific trade, or skip it.
          </p>
        </Reveal>

        <div ref={pipelineRef} className="mb-20">
          <div className="flex flex-col md:flex-row md:items-stretch gap-3 md:gap-0">
            {STEPS.map((step, i) => (
              <div key={step.title} className="flex-1 flex items-center md:items-stretch">
                <div data-pipeline-step className="instrument-panel flex-1 p-5 flex flex-col justify-center">
                  <span className="font-mono-tab text-[11px] text-signal-cyan mb-1">
                    {String(i + 1).padStart(2, "0")}
                  </span>
                  <span className="text-sm font-semibold text-paper mb-1">{step.title}</span>
                  <span className="text-xs text-paper-dim">{step.detail}</span>
                </div>
                {i < STEPS.length - 1 && (
                  <div className="hidden md:flex items-center px-2 text-paper-dim" aria-hidden="true">
                    &rarr;
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>

        {/* --- Interactive Lab --------------------------------------------- */}
        <Reveal>
          <p className="font-mono-tab text-xs uppercase tracking-[0.2em] text-signal-sage mb-3">
            Meta-Labeling Lab
          </p>
          <h3 className="font-display text-2xl md:text-3xl font-semibold mb-3">
            Pick a real candidate. Watch the model decide.
          </h3>
          <p className="max-w-2xl text-paper-dim mb-8 text-sm">
            Every entry below is a real 20-day Donchian breakout, re-scored with the frozen model
            spec (identical code, TRAIN-only fit) purely to expose the decision at candidate
            granularity. Development and Final Holdout are shown because both independently
            reproduce their published aggregate figures exactly &mdash; Validation is held back
            pending reconciliation of a data-snapshot discrepancy (see the audit report).
          </p>
        </Reveal>

        <Reveal>
          <div className="flex flex-wrap items-center gap-2 mb-4">
            {(Object.keys(PARTITION_LABEL) as Partition[]).map((p) => (
              <button
                key={p}
                onClick={() => {
                  setSelectedId(null);
                  setPartition(p);
                }}
                aria-pressed={partition === p}
                className={`font-mono-tab text-xs px-3 py-1.5 rounded-full border transition-colors ${
                  partition === p
                    ? "border-signal-cyan text-signal-cyan bg-signal-cyan/10"
                    : "border-hairline text-paper-dim hover:text-paper"
                }`}
              >
                {PARTITION_LABEL[p]}
              </button>
            ))}
            <span className="mx-2 h-4 w-px bg-hairline hidden sm:block" aria-hidden="true" />
            {([
              ["all", "All"],
              ["taken", "Taken"],
              ["rejected", "Rejected"],
            ] as [DecisionFilter, string][]).map(([key, label]) => (
              <button
                key={key}
                onClick={() => setDecisionFilter(key)}
                aria-pressed={decisionFilter === key}
                className={`font-mono-tab text-xs px-3 py-1.5 rounded-full border transition-colors ${
                  decisionFilter === key
                    ? "border-paper text-paper bg-panel-raised"
                    : "border-hairline text-paper-dim hover:text-paper"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          <p className="font-mono-tab text-xs text-paper-dim mb-6">
            {aggregate.n} candidates &rarr; {aggregate.taken} taken
            {aggregate.winRate !== null && <> &rarr; {(aggregate.winRate * 100).toFixed(1)}% win rate on those taken</>}
          </p>
        </Reveal>

        <div className="grid gap-6 lg:grid-cols-[280px_1fr] mb-16 items-start">
          {/* Candidate list */}
          <Reveal>
            <div
              className="instrument-panel p-2 max-h-[420px] overflow-y-auto flex flex-col gap-1"
              role="group"
              aria-label={`Candidates in ${PARTITION_LABEL[partition]}`}
            >
              {filteredCandidates.length === 0 && (
                <p className="text-xs text-paper-dim p-3">No candidates match this filter.</p>
              )}
              {filteredCandidates.map((c) => (
                <button
                  key={c.id}
                  aria-pressed={c.id === selected.id}
                  onClick={() => setSelectedId(c.id)}
                  className={`flex items-center justify-between gap-2 rounded px-3 py-2 text-left transition-colors ${
                    c.id === selected.id ? "bg-panel-raised" : "hover:bg-panel-raised/60"
                  }`}
                >
                  <span className="flex items-center gap-2 min-w-0">
                    <span
                      className={`h-1.5 w-1.5 shrink-0 rounded-full ${c.take_trade ? "bg-signal-sage" : "bg-paper-dim/50"}`}
                      aria-hidden="true"
                    />
                    <span className="font-mono-tab text-xs text-paper truncate">{c.signal_date}</span>
                  </span>
                  <span
                    className={`font-mono-tab text-[10px] uppercase tracking-wide px-1.5 py-0.5 rounded shrink-0 ${
                      c.side === "long" ? "text-signal-cyan" : "text-signal-amber"
                    }`}
                  >
                    {c.side === "long" ? "L" : "S"}
                  </span>
                </button>
              ))}
            </div>
          </Reveal>

          {/* Detail panel */}
          <div ref={detailRef}>
            <InstrumentPanel
              label={`Candidate \u00b7 ${selected.signal_date}`}
              title={`${selected.side.toUpperCase()} \u00b7 entry ${selected.entry_date}`}
            >
              <div className="flex gap-1 mb-6 -mt-1">
                {([
                  ["snapshot", "Snapshot"],
                  ["replay", "Replay"],
                ] as [typeof view, string][]).map(([key, label]) => (
                  <button
                    key={key}
                    onClick={() => setView(key)}
                    aria-pressed={view === key}
                    className={`font-mono-tab text-[11px] uppercase tracking-wide px-2.5 py-1 rounded transition-colors ${
                      view === key ? "bg-panel-raised text-paper" : "text-paper-dim hover:text-paper"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>

              {view === "replay" ? (
                replay.windows[selected.id] ? (
                  <div>
                    <ReplayChart
                      bars={replay.windows[selected.id].bars}
                      signalIndex={replay.windows[selected.id].signal_index_in_window}
                      entryPrice={selected.entry_price}
                      profitBarrier={selected.profit_barrier}
                      stopBarrier={selected.stop_barrier}
                      side={selected.side}
                      horizonBars={selected.horizon_bars}
                      won={selected.outcome_label === 1}
                    />
                    <p className="text-xs text-paper-dim mt-3">
                      Real daily bars, {replay.lead_bars} before the breakout through resolution.
                      Cyan line marks the breakout day; the filled dot marks entry; the ring marks
                      where the barrier resolved &mdash; this one {selected.outcome_label === 1 ? "won" : "lost"}.
                    </p>
                  </div>
                ) : (
                  <p className="text-xs text-paper-dim">No price window available for this candidate.</p>
                )
              ) : (
                <>
                  <div className="grid grid-cols-3 gap-3 mb-6 font-mono-tab text-xs">
                    <div>
                      <div className="text-paper-dim uppercase text-[10px] mb-1">Entry</div>
                      <div className="text-paper">{selected.entry_price.toFixed(2)}</div>
                    </div>
                    <div>
                      <div className="text-paper-dim uppercase text-[10px] mb-1">Profit barrier</div>
                      <div className="text-signal-sage">{selected.profit_barrier.toFixed(2)}</div>
                    </div>
                    <div>
                      <div className="text-paper-dim uppercase text-[10px] mb-1">Stop barrier</div>
                      <div className="text-signal-rust">{selected.stop_barrier.toFixed(2)}</div>
                    </div>
                  </div>

                  <div className="mb-6">
                    <p className="font-mono-tab text-[11px] uppercase tracking-[0.1em] text-paper-dim mb-3">
                      Feature snapshot (point-in-time)
                    </p>
                    <FeatureBars features={selected.features} ranges={ranges} />
                  </div>

                  <div className="mb-6">
                    <ProbabilityMeter
                      probability={selected.predicted_probability}
                      threshold={selected.decision_threshold}
                      decision={selected.take_trade}
                    />
                  </div>
                </>
              )}

              <div className="flex flex-wrap items-center gap-3 border-t border-hairline pt-4">
                <span
                  className={`font-mono-tab text-xs uppercase tracking-wide px-2.5 py-1 rounded ${
                    selected.take_trade
                      ? "bg-signal-sage/15 text-signal-sage"
                      : "bg-paper-dim/10 text-paper-dim"
                  }`}
                >
                  {selected.take_trade ? "Taken" : "Rejected"}
                </span>
                <span className="text-paper-dim" aria-hidden="true">&rarr;</span>
                <span
                  className={`font-mono-tab text-xs uppercase tracking-wide px-2.5 py-1 rounded ${
                    selected.outcome_label === 1
                      ? "bg-signal-sage/15 text-signal-sage"
                      : "bg-signal-rust/15 text-signal-rust"
                  }`}
                >
                  {selected.outcome_label === 1 ? "Won" : "Lost"} &middot; {selected.barrier_hit.replace("_", " ")}
                </span>
                <span className="font-mono-tab text-xs text-paper-dim">
                  {(selected.return_at_touch * 100).toFixed(2)}% at touch &middot; {selected.horizon_bars}d horizon
                </span>
              </div>
              {!selected.take_trade && (
                <p className="text-xs text-paper-dim mt-3">
                  Rejected candidates are never traded &mdash; the outcome above is shown only
                  because the Triple-Barrier label exists for every candidate regardless of the
                  model&rsquo;s decision, letting you check the model&rsquo;s judgment against
                  what actually happened.
                </p>
              )}

              <div className="flex flex-wrap gap-x-6 gap-y-2 mt-4 pt-4 border-t border-hairline">
                {view === "snapshot" ? (
                  <button
                    onClick={() => setView("replay")}
                    className="font-mono-tab text-xs text-signal-cyan hover:text-paper transition-colors"
                  >
                    Replay this trade &rarr;
                  </button>
                ) : (
                  <button
                    onClick={() => setView("snapshot")}
                    className="font-mono-tab text-xs text-signal-cyan hover:text-paper transition-colors"
                  >
                    Inspect model decision &rarr;
                  </button>
                )}
                <button
                  onClick={() => requestCandidate(selected.id, "risk-lab")}
                  className="font-mono-tab text-xs text-signal-cyan hover:text-paper transition-colors"
                >
                  Use this candidate in Risk Simulator &rarr;
                </button>
              </div>
            </InstrumentPanel>
          </div>
        </div>

        {/* --- Frozen spec + Validation aggregate (unchanged partition) ----- */}
        <div className="grid gap-6 md:grid-cols-2">
          <Reveal>
            <InstrumentPanel label="Frozen model">
              <ul className="font-mono-tab text-sm flex flex-col gap-2">
                <li className="flex justify-between">
                  <span className="text-paper-dim">Estimators</span>
                  <span>{model.meta_model.parameters.n_estimators}</span>
                </li>
                <li className="flex justify-between">
                  <span className="text-paper-dim">Max depth</span>
                  <span>{model.meta_model.parameters.max_depth}</span>
                </li>
                <li className="flex justify-between">
                  <span className="text-paper-dim">Min samples/leaf</span>
                  <span>{model.meta_model.parameters.min_samples_leaf}</span>
                </li>
                <li className="flex justify-between">
                  <span className="text-paper-dim">Decision threshold</span>
                  <span>{model.meta_model.decision_threshold.toFixed(2)}</span>
                </li>
              </ul>
              <p className="text-xs text-paper-dim mt-4">
                Three-level trees. The simplicity is deliberate &mdash; treated as a feature,
                not a limitation.
              </p>
            </InstrumentPanel>
          </Reveal>
          <Reveal delay={0.1}>
            <InstrumentPanel label="Validation outcome (aggregate only)" title="2023–2024">
              <p className="text-3xl font-mono-tab font-semibold mb-2">
                {validation.validation_metrics.candidate_trades} &rarr; {validation.validation_metrics.selected_trades}
              </p>
              <p className="text-xs text-paper-dim">
                {rejected} candidate signals rejected. The rest were sized and taken. Shown as
                published aggregates only &mdash; not browsable candidate-by-candidate above (see
                the note under the Lab heading).
              </p>
            </InstrumentPanel>
          </Reveal>
        </div>
      </Container>
    </section>
  );
}
