"use client";

import { useCallback, useMemo, useState } from "react";
import { Container } from "@/components/layout/Container";
import { InstrumentPanel } from "@/components/ui/InstrumentPanel";
import { MetricStat } from "@/components/ui/MetricStat";
import { LabSlider } from "@/components/ui/LabSlider";
import { Reveal } from "@/components/motion/Reveal";
import { getRiskResults, getCandidateExplorer, formatUsd, formatPctPlain } from "@/lib/data";
import { useCandidateBridge } from "@/lib/candidate-bridge";

const TRADING_DAYS_PER_YEAR = 252;

export function RiskSection() {
  const risk = getRiskResults();
  const explorer = getCandidateExplorer();
  const sizingEntries = Object.entries(risk.validation_integer_contracts_cap2);

  const FROZEN_CAPITAL = risk.reference_portfolio_capital;
  const FROZEN_TARGET_VOL = risk.target_annualized_volatility;
  const MULTIPLIER = risk.contract_point_multiplier;
  const MIN_CONTRACTS = 1;
  const MAX_CONTRACTS = 2;

  // Real observed ranges, computed from the same 74 already-verified
  // candidates every other Lab uses — never an invented bound.
  const priceRange = useMemo(() => {
    const prices = explorer.candidates.map((c) => c.entry_price);
    return { min: Math.min(...prices), max: Math.max(...prices) };
  }, [explorer]);
  const volRange = useMemo(() => {
    const vols = explorer.candidates
      .map((c) => c.features.vol_realized_20d)
      .filter((v): v is number => v !== null && v !== undefined);
    return { min: Math.min(...vols), max: Math.max(...vols) };
  }, [explorer]);

  const firstCandidate = explorer.candidates[0];

  const [capital, setCapital] = useState(FROZEN_CAPITAL);
  const [targetVol, setTargetVol] = useState(FROZEN_TARGET_VOL);
  const [entryPrice, setEntryPrice] = useState(firstCandidate?.entry_price ?? priceRange.min);
  const [realizedVol, setRealizedVol] = useState(
    firstCandidate?.features.vol_realized_20d ?? volRange.min
  );
  const [anchorId, setAnchorId] = useState<string>(firstCandidate?.id ?? "");
  const [arrivedFromMetaLabeling, setArrivedFromMetaLabeling] = useState(false);
  const [lastHandledRequestId, setLastHandledRequestId] = useState<string | null>(null);

  const { requestedCandidateId, consumeRequest } = useCandidateBridge();

  const matchesFrozenSettings = capital === FROZEN_CAPITAL && targetVol === FROZEN_TARGET_VOL;

  // --- Live formula, ported term-for-term from src/risk/sizing.py -------
  // (verified against the published Validation aggregate before shipping;
  // see reports/p2_data_feasibility_audit.md and interactive_lab_contract.md).
  const annualizedVol = realizedVol * Math.sqrt(TRADING_DAYS_PER_YEAR);
  const contractNominal = entryPrice * MULTIPLIER;
  const contractDollarVol = contractNominal * annualizedVol;
  const targetDollarVol = capital * targetVol;
  const nCont = contractDollarVol > 0 ? targetDollarVol / contractDollarVol : 0;
  const nInt = Math.min(Math.max(Math.round(nCont), MIN_CONTRACTS), MAX_CONTRACTS);
  const totalNominal = nInt * contractNominal;
  const leverage = capital > 0 ? totalNominal / capital : 0;

  const loadAnchor = useCallback(
    (id: string) => {
      const c = explorer.candidates.find((cand) => cand.id === id);
      if (!c) return;
      setAnchorId(id);
      setEntryPrice(c.entry_price);
      if (c.features.vol_realized_20d !== null && c.features.vol_realized_20d !== undefined) {
        setRealizedVol(c.features.vol_realized_20d);
      }
    },
    [explorer]
  );

  // One-shot adoption of a candidate handed over from another Lab (currently
  // Meta-Labeling), using React's "adjust state while rendering" pattern
  // rather than an effect — this is not a permanent binding, the simulator
  // remains freely and independently adjustable immediately afterward.
  if (requestedCandidateId && requestedCandidateId !== lastHandledRequestId) {
    setLastHandledRequestId(requestedCandidateId);
    loadAnchor(requestedCandidateId);
    setArrivedFromMetaLabeling(true);
    consumeRequest();
  }

  return (
    <section id="risk" className="border-t border-hairline py-24 md:py-32">
      <Container>
        <Reveal>
          <p className="font-mono-tab text-xs uppercase tracking-[0.2em] text-signal-cyan mb-3">
            Stage 04 &middot; Risk
          </p>
          <h2 className="font-display text-3xl md:text-5xl font-semibold mb-4">
            Volatility-targeted, integer-contract sizing.
          </h2>
          <p className="max-w-2xl text-paper-dim mb-10">
            This is a research sizing model, not a brokerage or trading interface.
          </p>
        </Reveal>

        <div className="grid grid-cols-3 gap-8 mb-10">
          <MetricStat value={formatUsd(FROZEN_CAPITAL)} label="Frozen reference capital" />
          <MetricStat value={formatPctPlain(FROZEN_TARGET_VOL)} label="Frozen target volatility" />
          <MetricStat value="1–2" label="Contract cap" />
        </div>

        <div className="grid gap-6 md:grid-cols-2 mb-16">
          <Reveal>
            <InstrumentPanel label="Formula (frozen, exact)">
              <p className="font-mono-tab text-xs text-paper leading-relaxed break-words">
                {risk.dimensional_formula}
              </p>
              <p className="font-mono-tab text-xs text-paper-dim leading-relaxed break-words mt-3">
                {risk.integer_conversion_policy}
              </p>
              <p className="text-xs text-paper-dim mt-4">
                Realized_Ann_Vol = 20-day realized daily volatility &times; &radic;252, per{" "}
                <code className="font-mono-tab text-paper">src/risk/sizing.py</code>.
              </p>
            </InstrumentPanel>
          </Reveal>
          <Reveal delay={0.1}>
            <InstrumentPanel label="Published sizing" title="Validation, 15 real trades — shown exactly as published">
              <ul className="flex flex-col gap-2">
                {sizingEntries.map(([contracts, count]) => (
                  <li key={contracts} className="flex items-center justify-between font-mono-tab text-sm">
                    <span>{contracts} contract{contracts !== "1" ? "s" : ""}</span>
                    <span className="text-paper-dim">{count} trades</span>
                  </li>
                ))}
              </ul>
              <p className="text-xs text-paper-dim mt-4">{risk.operational_conclusion}</p>
              <p className="text-[11px] text-paper-dim/70 mt-3 border-t border-hairline pt-3">
                This panel is the artifact as published &mdash; not reconstructed by the simulator below.
              </p>
            </InstrumentPanel>
          </Reveal>
        </div>

        {/* --- Risk Lab (interactive) --------------------------------- */}
        <Reveal>
          <p className="font-mono-tab text-xs uppercase tracking-[0.2em] text-signal-sage mb-3">
            Risk Lab
          </p>
          <h3 className="font-display text-2xl md:text-3xl font-semibold mb-3">
            Size a position, using the frozen formula.
          </h3>
          <p className="max-w-2xl text-paper-dim mb-8 text-sm">
            Every output below is computed live from the exact formula above &mdash; nothing here is
            looked up or reconstructed from history. Price and volatility default to a real verified
            trade; capital and target volatility default to the frozen settings. Change any of the
            four to explore &mdash; you are never editing the frozen system itself, only simulating
            against it.
          </p>
        </Reveal>

        <Reveal>
          <div id="risk-lab" className="flex flex-wrap items-center gap-3 mb-6 scroll-mt-24">
            <select
              value={anchorId}
              onChange={(e) => {
                loadAnchor(e.target.value);
                setArrivedFromMetaLabeling(false);
              }}
              className="font-mono-tab text-xs bg-panel border border-hairline rounded px-2.5 py-1.5 text-paper"
              aria-label="Load a real trade's entry price and volatility"
            >
              {explorer.candidates.map((c) => (
                <option key={c.id} value={c.id}>
                  Real trade &middot; {c.signal_date} &middot; {c.side}
                </option>
              ))}
            </select>
            <button
              onClick={() => {
                setCapital(FROZEN_CAPITAL);
                setTargetVol(FROZEN_TARGET_VOL);
              }}
              className="font-mono-tab text-xs px-3 py-1.5 rounded-full border border-hairline text-paper-dim hover:text-paper transition-colors"
            >
              Reset capital / target vol to frozen
            </button>
            {arrivedFromMetaLabeling && (
              <span className="font-mono-tab text-[11px] uppercase tracking-wide px-2.5 py-1 rounded bg-signal-sage/15 text-signal-sage">
                Loaded from Meta-Labeling Lab
              </span>
            )}
            <span
              className={`font-mono-tab text-[11px] uppercase tracking-wide px-2.5 py-1 rounded ml-auto ${
                matchesFrozenSettings ? "bg-signal-cyan/10 text-signal-cyan" : "bg-signal-amber/15 text-signal-amber"
              }`}
            >
              {matchesFrozenSettings ? "Matches frozen settings" : "Simulated \u2014 capital/target vol differ from frozen"}
            </span>
          </div>

          <div className="grid gap-6 lg:grid-cols-2 items-start">
            <div className="instrument-panel p-6 flex flex-col gap-7">
              <LabSlider
                label="Capital"
                value={capital}
                min={10000}
                max={1000000}
                step={5000}
                onChange={setCapital}
                format={formatUsd}
              />
              <LabSlider
                label="Target annualized volatility"
                value={targetVol}
                min={0.02}
                max={0.3}
                step={0.005}
                onChange={setTargetVol}
                format={(v) => formatPctPlain(v)}
              />
              <LabSlider
                label="Entry price"
                value={entryPrice}
                min={Math.floor(priceRange.min)}
                max={Math.ceil(priceRange.max)}
                step={0.25}
                onChange={(v) => {
                  setEntryPrice(v);
                  setAnchorId("");
                  setArrivedFromMetaLabeling(false);
                }}
                format={(v) => v.toFixed(2)}
                rangeHint={`Real range across 74 verified trades: ${priceRange.min.toFixed(2)}\u2013${priceRange.max.toFixed(2)}`}
              />
              <LabSlider
                label="Realized vol (20d, daily)"
                value={realizedVol}
                min={volRange.min}
                max={volRange.max}
                step={0.0001}
                onChange={(v) => {
                  setRealizedVol(v);
                  setAnchorId("");
                  setArrivedFromMetaLabeling(false);
                }}
                format={(v) => `${(v * 100).toFixed(2)}%`}
                rangeHint={`Real range across 74 verified trades: ${(volRange.min * 100).toFixed(2)}\u2013${(volRange.max * 100).toFixed(2)}%`}
              />
            </div>

            <div className="instrument-panel p-6 flex flex-col">
              <div className="grid grid-cols-2 gap-6 mb-6">
                <MetricStat value={nCont.toFixed(3)} label="Continuous contracts" />
                <MetricStat
                  value={String(nInt)}
                  label="Integer contracts (capped)"
                  tone={nInt >= MAX_CONTRACTS ? "caution" : "positive"}
                  size="lg"
                />
                <MetricStat value={formatUsd(totalNominal)} label="Nominal exposure" />
                <MetricStat value={`${leverage.toFixed(2)}\u00d7`} label="Leverage on capital" />
              </div>
              <p className="text-xs text-paper-dim pt-4 border-t border-hairline">
                N<sub>cont</sub> = ({formatUsd(capital)} &times; {formatPctPlain(targetVol)}) / ({entryPrice.toFixed(2)} &times;{" "}
                {MULTIPLIER} &times; {(annualizedVol * 100).toFixed(2)}% annualized) = {nCont.toFixed(4)} &rarr; capped
                integer: {nInt}
              </p>
            </div>
          </div>
        </Reveal>
      </Container>
    </section>
  );
}
