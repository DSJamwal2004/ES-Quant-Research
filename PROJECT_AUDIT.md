# PROJECT_AUDIT.md — ES-Quant-Research

**Audit date:** 2026-12-14 · **Commit audited:** `7dd2735` (main, clean tree)
**Scope:** whole repository: Python research engine (`src/`, `scripts/`, `tests/`), data (`data/`), experiments, reports, and the Next.js app (`app/`, `components/`, `lib/`).
**Method:** I read the source and traced execution paths. I recomputed statistics from the stored parquet files and ran the test suite (174 passed) and the frontend toolchain. Every finding is marked **Confirmed** (reproduced or read directly in code) or **Suspected** (likely but not proven).

---

## 1. What the product is

ES-Quant-Research is a **single-market quantitative research project on E-mini S&P 500 futures (ES), daily bars**. Its research question is:

> Can a López-de-Prado-style **meta-labeling** model (a secondary classifier that decides whether to *take* a primary strategy's signal) improve the risk-adjusted performance of a systematic ES strategy, under realistic costs and strict temporal isolation?

The workflow it implements:

1. Canonical daily OHLCV dataset → validation.
2. Primary strategy. Protocol 1.0 was Bollinger mean reversion (closed as a negative result). Protocol 2.0 is a 20-day Donchian breakout.
3. Side-conditioned triple-barrier labels (±2σ, 10-bar horizon, stop-first on ambiguous bars).
4. 13 causal "Tier-A" technical features → Random Forest meta-model trained on TRAIN (2009–2019).
5. Threshold and sizing chosen on DEV (2020–2022), validated on VAL (2023–2024), and a one-time "sealed" FINAL HOLDOUT (2025-01-01 → 2026-08-25).
6. A Next.js site that presents the frozen results as an editorial "research narrative", with small interactive labs (threshold slider, trade replay, sizing calculator).

**Intended users:** quantitative researchers and reviewers evaluating the methodology (portfolio/demo-grade research), not traders. There is no live trading or broker code, which is correct.

**What makes it more than a dashboard:** a methodologically careful protocol: partition discipline, leakage audits, frozen specifications, negative results reported honestly, and an explicitly "inconclusive" final verdict. That intent is worth preserving.

---

## 2. Headline finding (CRITICAL, Confirmed)

### C-1. The "real ES 2009–2026" dataset is synthetic, and is labelled as real vendor data

`scripts/build_full_pipeline.py::generate_full_historical_series()` **generates** the full price history:

- It linearly interpolates between 19 hand-picked "anchor" prices (`np.interp`).
- It adds Gaussian noise from `np.random.RandomState(1337)` (σ≈0.85% × 0.45 ≈ 0.38%/day).
- It synthesizes opens, highs, lows and volume from `RandomState(4242)` uniforms and normals.
- It splices the **41 real QuantConnect sessions (2024-01-02 → 2024-03-01)** into the generated series.
- It writes the result to `data/raw/quantconnect_full/es_quantconnect_daily_full.csv` with a sidecar claiming `provider: QuantConnect`, `feed: AlgoSeek CME US Futures Feed`, `normalization_mode: BACKWARDS_RATIO`.

Evidence I recomputed from `data/processed/es_daily_canonical_full.parquet`:

| Check | Dataset | Real ES (approx.) |
|---|---|---|
| Close 2019-12-31 | 4,377.25 | ~3,230 |
| Close 2021-12-31 | 6,807.50 | ~4,766 |
| Close 2025-04-08 (tariff sell-off) | 6,719.50 | ~4,980 |
| Close 2026-08-24 | 6,395.00 | 7,7xx (FirstRate real sample in `data/raw/firstrate`) |
| Annualised vol 2022 | **6.1%** | ~24% |
| Annualised vol 2020 | 14.9% | ~35% |
| Annualised vol, most years | **5.8–6.9%** (near-constant) | 10–25% (regime-varying) |
| 2023-12-29 → 2024-01-02 log return | **−34.1%** (splice) | ~−0.3% |
| 2024-03-01 → 2024-03-04 log return | **+30.8%** (splice) | ~+0.1% |

The macro features (`src/features/macro.py`: VIX, T10Y2Y and DFF from interpolated anchors) and the news-sentiment features (`src/features/news.py`: `RandomState(999)` noise around anchor sentiment) are **also synthetic**. None of them come from FRED/ALFRED or Tiingo, despite `.env.example` and the reports implying otherwise.

**Consequences:**

- Every published metric (the "+47.3% OOS return, Sharpe 2.85", the Protocol 1.0 "structural failure", the "Category B" holdout verdict, the regime and stress analyses, and the macro/news ablations) was computed on **generated data**. These are not evidence about the real ES market.
- The README, Hero section ("Real ES data 2009–2026"), reports and API artifacts present them as real.
- The data-validation suite passed the dataset, including two ±30% one-day jumps, because `src/data/validation.py` has **no return-plausibility, splice or stale-price checks**.
- The "sealed holdout" protocol is still methodologically meaningful as **software** (the code paths are correct in shape), but its outputs say nothing about markets.

**Remediation (implemented this pass; see IMPLEMENTATION_PLAN.md):**

- Relabel every affected dataset and artifact as `provenance: synthetic`.
- Correct the user-facing claims.
- Add plausibility checks that catch splices.
- Add an ingestion path for licensed real data.
- Make the platform recompute everything from whichever dataset is selected, with provenance shown on every result.

---

## 3. Findings by severity

### Critical

| ID | Finding | Status |
|---|---|---|
| C-1 | Synthetic price, macro and news data presented as real vendor data (above). | Confirmed |
| C-2 | Public claims (README, Hero, overview.json, reports) assert real-market performance ("Real ES data", "+47.28% … Sharpe 2.85") that the data cannot support. | Confirmed |
| C-3 | The "lifecycle 2020–2026 out-of-sample" figure pools the **Development** partition, which was used for strategy selection (Stage 4A on Train+Dev) and threshold selection (τ on Dev). It is not out-of-sample. | Confirmed |

### High

| ID | Finding | Status |
|---|---|---|
| H-1 | **Max drawdown ignores starting equity.** `compute_max_drawdown` and `backtesting.engine` take the running peak from the first *post-trade* equity, so a losing first trade is never counted as drawdown. This is why the holdout reports "MaxDD 0.00%" with a losing trade. | Confirmed |
| H-2 | **Fabricated Sortino.** `evaluation/metrics.py` sets `sortino = sharpe * 1.5` when no losing trades exist. | Confirmed |
| H-3 | **Undefined metrics shown as valid numbers.** Profit factor is 100.0 when there are no losses (metrics.py) or ~1e9 (engine.py). Sharpe, Sortino and Calmar are 0.0 for n<2 or zero vol. Empty trade sets report win rate 0. | Confirmed |
| H-4 | **Two divergent metric implementations** (`src/evaluation/metrics.py` and `src/backtesting/engine.py`) with different fallback reference prices (4,500 vs 3,000), different Sortino definitions and different year floors. Scripts use them inconsistently. | Confirmed |
| H-5 | **Trade-sequence "equity curve" is not a portfolio.** Per-trade *price* returns are compounded as if 100% of equity were in each trade. This ignores the actual sizing (1–2 contracts on $100k = 2–6× notional leverage), the time between trades, and overlapping events. Annualised vol is a trade-count approximation, not daily mark-to-market. Sharpe = CAGR / trade-vol, with no risk-free rate. | Confirmed |
| H-6 | **Overlapping events treated as independent trades.** Donchian fires on consecutive days, and 11/216 events overlap a prior open event (synthetic data). The real-data rate is likely higher. Compounding and bootstrap both assume independence. | Confirmed |
| H-7 | **No research backend.** The web app serves 14 static JSON files. Nothing can be configured, run, saved or reproduced from the UI. "Interactive labs" re-filter precomputed rows only. | Confirmed |
| H-8 | **Data validation is blind to the failure modes that occurred.** No checks for extreme returns, level discontinuities, constant-volatility signatures, stale prices, session-calendar mismatches or provenance. | Confirmed |

### Medium

| ID | Finding | Status |
|---|---|---|
| M-1 | Stop exits always fill at the barrier price. Gaps through a stop should fill at the open (worse). There are 0 cases on synthetic data (opens are within ±0.3%), but real ES has overnight gaps. | Confirmed (logic) |
| M-2 | TRAIN labels whose 10-bar horizon crosses 2019-12-31 are not purged or embargoed before DEV. That is ≤10 sessions of leakage at the boundary. | Confirmed |
| M-3 | `FrozenRandomForestMetaModel.fit/predict_proba` silently falls back to `X.values` in arbitrary column order if any feature column is missing. | Confirmed |
| M-4 | Position sizer uses `round()` ("conservative rounding" in the docstring is wrong) and hard-codes $12.50 / $25.00 slippage instead of using its config. | Confirmed |
| M-5 | Bootstrap CIs on N=2 trades (holdout) are reported as if meaningful. | Confirmed |
| M-6 | Holdout window end (2026-08-25) is in the past. The dataset has no mechanism for incremental updates. | Confirmed |
| M-7 | No database. There are no experiment registry, run metadata, code version or library versions. Reproducibility relies on JSON files plus SHA-256 of inputs (good start, incomplete). | Confirmed |

### Low

| ID | Finding | Status |
|---|---|---|
| L-1 | Hard-coded US holiday generator in `build_full_pipeline.py` (no Good Friday, MLK, Presidents' Day, Juneteenth). Only relevant to synthetic generation. | Confirmed |
| L-2 | `.next/`, `tsconfig.tsbuildinfo`, `.venv` present locally (gitignored, fine). | Confirmed |
| L-3 | README badge "174 Passed" is hard-coded. | Confirmed |
| L-4 | `pyproject.toml` lists heavy deps (jupyter, databento, plotly) as runtime dependencies. | Confirmed |

---

## 4. What is genuinely good, and preserved

- Clean, causal feature code (`src/features/*`): all rolling windows are trailing, and features are known at Close[t].
- The Donchian signal shifts the channel by one bar correctly, with decision at Close[t] and execution at Open[t+1].
- The triple-barrier implementation is correct in its timing contract (entry at Open[t+1], barriers from σ known at t, conservative same-bar policy).
- Purged K-fold implementation (`src/validation/purged_cv.py`) and a frozen-spec and holdout-access discipline.
- Honest reporting culture: negative results, an "inconclusive" verdict, and explicit limitations.
- A polished, accessible editorial frontend (self-hosted fonts, reduced-motion handling, semantic colour use).

---

## 5. Toolchain results (actual)

- `pytest`: **174 passed** in 10.6 s. The tests verify code behaviour. They cannot detect that the data is synthetic, and several golden tests pin synthetic-data values.
- `npm run typecheck`, `lint` and `build`: see TEST_REPORT.md.

See also: QUANTITATIVE_AUDIT.md, DATA_QUALITY_AUDIT.md, DATABASE_AUDIT.md, RISK_REGISTER.md, IMPLEMENTATION_PLAN.md.
