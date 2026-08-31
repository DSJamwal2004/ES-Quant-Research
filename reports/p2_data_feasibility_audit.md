# P2 Data-Feasibility &amp; Reconciliation Audit

Trade Replay, Risk Simulator, Stress Lab, Feature Explorer, Leakage Timeline — audited before writing any UI, following the same reconciliation-gate discipline used for the Meta-Labeling Lab's candidate data. Nothing below was inferred; every figure cited was read directly from the artifact named next to it.

---

## 1. Trade Replay

**What it needs**: real OHLCV price bars around each candidate, alongside the feature/probability/decision/outcome data the Meta-Labeling Lab already exposes.

**Authoritative source**: `data/processed/es_daily_canonical_full.parquet` (4,375 real daily bars, 2009-05-01 → 2026-08-25) sliced around the **already-safety-gated** 74 candidates in `candidates.json`. No new signal, label, or model computation — this only attaches real price bars to candidates whose features/probability/decision/outcome were already independently verified against `experiments/stage5/final_holdout_results.json` and `reports/stage4b_meta_label_results.md`.

**Reconciliation check performed**: confirmed every one of the 74 candidates' `signal_date` exists in the canonical series, and that a price window (20 bars before signal through resolution) is available. **1 of 74** (`2026-08-24-L`, the very last candidate — resolved 1 bar after entry, right at the edge of the dataset) has no bars left over for post-resolution visual padding. This is a windowing/padding technicality, not a data mismatch: the actual resolution bar is present and correct. Handled by capping the padding to whatever's available rather than excluding a real, correctly-resolved trade.

**Exclusions**: none required. Validation is excluded from the source candidate set for the same reason it's excluded everywhere else (see the prior audit) — Trade Replay inherits that boundary automatically since it only ever looks up candidates that are already in `candidates.json`.

**Verdict**: **Provably safe.** No new reconciliation risk introduced.

---

## 2. Feature Explorer

**What it needs**: the 13 features' definitions (already in `feature_metadata.json` — static, definitional, never in question) plus, ideally, real distributions to make "historical context" concrete rather than a formula sheet.

**Authoritative source**: `feature_metadata.json` for definitions; the same 74 already-verified candidates' `features` blocks in `candidates.json` for real observed distributions (this is the exact same data already trusted for the Meta-Labeling Lab, viewed from a per-feature angle instead of a per-candidate angle).

**Reconciliation check performed**: none needed — no new derivation occurs. This Lab would be a second view onto data whose integrity was already established.

**Exclusions**: none beyond the ones already in force (Validation candidates not included).

**Verdict**: **Provably safe.**

---

## 3. Leakage Timeline

**What it needs**: partition boundary dates (TRAIN ≤ 2019-12-31, DEVELOPMENT 2020–2022, VALIDATION 2023–2024, FINAL HOLDOUT 2025 → 2026-08-25) and, optionally, candidate dates plotted against them.

**Authoritative source**: the boundary dates themselves are static configuration facts (`README.md`, `configs/research_protocol.yaml`), not derived statistics — there is nothing to reconcile. If candidate dates are overlaid, this audit recommends using only the already-verified Dev + Holdout set, for consistency with every other Lab, even though the raw Validation *candidate count* (26) independently reconciled earlier — mixing "some Validation fields are fine, others aren't" into one diagram is a harder thing for a visitor to trust correctly than one consistent boundary.

**Reconciliation check performed**: not applicable — no reconstruction occurs.

**Verdict**: **Provably safe.** Lowest data risk of the five, by construction.

---

## 4. Risk Simulator

**What it needs**: the position-sizing formula, and something real to size.

**Authoritative source**: `experiments/stage4d/position_sizing_audit.json`, which contains the exact frozen formula —

```
N_cont = (Capital × Target_Vol) / (Entry_Price × Multiplier × Realized_Ann_Vol)
N_int  = clip(round(N_cont), 1, N_max)
```

— and its own published aggregate over the 15 Validation-selected trades (`validation_continuous_contracts`: mean 0.2932, min 0.0322, max 0.4732; capped-at-2 histogram: 15 trades all round to 1 contract).

**Reconciliation check performed**: `experiments/stage4c/position_sizing_study.json` (read in full) independently confirms the mechanism behind the Stage 4B/4C figure gap found in the prior audit — Validation, Fixed-1-contract gives 2.68% cumulative return; the same 15 trades at the frozen 12.5%-target sizing give 4.96%. Win rate is identical (66.67%) in both rows, confirming sizing changes position size only, never which trades win. This is a useful cross-check of the earlier finding, not a new one.

**What this audit will *not* do**: reconstruct per-trade contract sizing for the 15 Validation trades. Even though the sizing formula depends only on point-in-time inputs (entry price, realized vol) rather than the forward-looking barrier outcome that caused the earlier Validation discrepancy, there is no independent Development- or Holdout-period equivalent of `position_sizing_audit.json` to check a reconstruction against, and this audit is not treating "probably unaffected" as "proven." Building a live per-trade sizing table for Validation stays out of scope.

**What is safe to build**: the formula itself is unambiguous and requires no reconstruction of anything historical. A live calculator — user-supplied capital and target volatility, applied to the exact published formula, anchored against **real** entry-price and realized-volatility values drawn from the already-verified Dev/Holdout candidates (not invented ranges) — needs no new reconciliation at all. The existing Validation aggregate can be shown as a fixed, already-published reference point (displayed exactly as it already is elsewhere on the site, not recomputed) alongside it.

**Verdict**: **Safe, with a firm scope boundary.** No candidate-level Validation sizing table; a formula-driven calculator anchored on Dev/Holdout data is fully supported.

---

## 5. Stress Lab

**What it needs**: Monte Carlo drawdown paths, regime buckets, year-by-year stability.

**Authoritative sources checked**:
- `experiments/stage4d/monte_carlo_bootstrap.json` — **percentile summaries only** (`drawdown_median/95th/worst_case`), explicitly computed from `"validation_trades_count": 15`. No raw per-reshuffle path data exists anywhere in the repository. A "watch the simulation run" interaction would require either fabricating plausible-looking paths (explicitly disallowed) or running a brand-new 1000-reshuffle simulation myself (which would be new statistical computation over data with an open, unresolved reconciliation question — out of scope for this pass).
- `experiments/stage4d/regime_stress_analysis.json` — VIX-regime buckets sum to 98 trades (25 + 31 + 42), a broader pool than the 15-trade Validation set, suggesting wider (likely Train+Dev+Validation) scope, but the exact partition composition is not stated in the file and was not independently re-derived in this pass.
- `experiments/stage4d/annual_stability_2009_2024.json` — an unexplained gap: 2023 is absent while 2024 (also inside Validation) is present, and 2014/2018 are also absent. The file's own doc-comment convention (in `lib/types.ts`) treats absent years as zero-trade years, which is a plausible, benign explanation (0 RF-selected trades in 2023 specifically) — but it was not verified in this pass, and given 2023's raw candidate count is known to be non-zero, this deserves a direct check before being treated as settled.

**Reconciliation check performed**: partial. The Monte Carlo scope is fully understood (and fully constrained). The regime/annual-stability artifacts' exact partition composition was not resolved in this pass — this Lab's data feasibility is genuinely **not yet proven**, in either direction.

**Verdict**: **Not provably safe yet.** Needs a dedicated reconciliation pass (same rigor as Meta-Labeling's) before any interactive build, specifically: (1) confirm which trades feed `regime_stress_analysis.json`'s 98-trade pool, (2) resolve the 2023 gap in annual stability. Recommend deferring.

---

## Ranking

| Rank | Lab | Research value | Data integrity | Interactivity potential | Implementation cost |
|---|---|---|---|---|---|
| 1 | **Trade Replay** | High — explicitly the first-named interaction in the original brief; completes the "watch a strategy generate a signal" causal chain with real price context | Proven safe — built entirely on already-verified data | High — animated/scrubbable real price action is the most visually compelling of the five | Low–medium — the hard part (candidate verification) is already done |
| 2 | **Risk Simulator** | High — position sizing is a genuine quant-recruiter signal | Safe with a firm scope boundary (no Validation per-trade reconstruction) | High — a live slider-driven calculator | Low — pure formula, no new derivation script needed |
| 3 | **Feature Explorer** | Medium-high — strong for technical evaluators, more reference than narrative | Proven safe — reuses only already-verified data | Medium — browsing, not manipulating consequences | Low |
| 4 | **Leakage Timeline** | Medium — a trust/credibility proof point more than an exploratory tool | Proven safe — lowest risk of the five by construction | Low-medium — inherently more diagram than instrument | Low |
| 5 | **Stress Lab** | Medium — recognizable sophistication signal, but data-constrained | **Not yet proven** — Monte Carlo is summary-only by design; regime/annual scope unresolved | Medium, capped by the lack of raw path data even if cleared | Medium — real investigative work needed before any build |

**Decision**: build Trade Replay. It ranks first on research value, is the only one of the five with data integrity fully proven end-to-end in this pass, and its cost is lower than its rank would suggest because the Meta-Labeling Lab already did the hard verification work it depends on.

---

## Implementation

Built as a **Snapshot / Replay** tab inside the existing Meta-Labeling Lab detail panel, rather than a third, separate candidate-picker — the candidate you select there is the candidate you replay; there's one "which trade am I looking at" control on the page, not three.

- `scripts/build_trade_replay_data.py`: slices real OHLCV bars (20 before signal, through resolution) from the canonical dataset around each of the 74 already-verified candidates. Asserts its own output is a subset of the verified candidate-ID set before writing anything.
- New artifact `trade_replay.json`, wired through the same load-and-republish step in `build_app_artifacts.py`, `GET /api/trade-replay`, `lib/data.ts::getTradeReplay()` — identical five-touch-point pattern as every other artifact.
- `components/ui/ReplayChart.tsx`: an SVG price path (real closing prices only) with the breakout day, entry, and both barrier levels marked, and the resolution point colored by real outcome. The line draws in using the same `stroke-dashoffset` technique already used in the project's own design preview — reusing the site's existing signature motion motif rather than inventing a new one.
- One windowing edge case (the last candidate in the dataset, right at its boundary) has less post-resolution padding than the other 73; handled by clamping the padding to what's really available, not by inventing bars or excluding a real, correctly-resolved trade.

**Tests after this build**: `pytest` 171/174 (same 3 pre-existing, unrelated failures), `typecheck`/`lint`/`build` clean, 15 API routes now live. Final holdout SHA-256 checked again — identical to the baseline recorded before any edit in this entire engagement.

