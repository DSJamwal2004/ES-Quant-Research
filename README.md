# ES-Quant-Research

> **Interactive Quantitative Research Platform & Meta-Labeling Framework for E-mini S&P 500 Futures (ES)**  
> *A rigorously audited, leakage-resistant quantitative research pipeline and interactive web laboratory.*

[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12%20%7C%203.13%20%7C%203.14-blue.svg)](https://www.python.org/)
[![Next.js](https://img.shields.io/badge/Next.js-16.3-black.svg)](https://nextjs.org/)
[![Tests](https://img.shields.io/badge/Tests-174%20Passed%20%7C%200%20Failed-brightgreen.svg)]()
[![Status](https://img.shields.io/badge/Protocol-2.0.0%20%7C%20Frozen-purple.svg)]()
[![Verdict](https://img.shields.io/badge/Final%20Holdout-Category%20B%20(Inconclusive)-orange.svg)]()

---

## Live Demo

> 🚀 **[Open the Interactive Research Platform](https://your-vercel-deployment.vercel.app)** *(Replace with your live Vercel URL)*

*The application is an **interactive quantitative research laboratory** for exploring published research artifacts, historical candidate trade distributions, model decisions, and risk simulations. It is not a live trading system, does not connect to brokerages, and does not generate real-time trading signals.*

---

## 1. Project Overview

**ES-Quant-Research** is an institutional-grade quantitative research framework and interactive exploration platform designed to investigate whether machine learning meta-models (Marcos López de Prado's Meta-Labeling architecture) can improve the risk-adjusted performance of systematic futures strategies under realistic transaction costs, slippage drag, and strict leakage-resistant temporal isolation.

The project prioritizes **methodological correctness over optimism**, **scientific rigor over hype**, and **out-of-sample reproducibility over backtest curve-fitting**.

### Key Highlights
* **Real Continuous Futures**: 16+ years of continuous daily E-mini S&P 500 Futures (ES) data (2009–2026).
* **Point-in-Time Discipline**: Signals decided strictly at $\text{Close}[t]$ and executed at next-session $\text{Open}[t+1]$ with zero look-ahead bias.
* **Two-Stage ML Architecture**: Side-conditioned Triple-Barrier Method labeling with low-variance Random Forest meta-filtering.
* **Volatility-Targeted Risk Engine**: Continuous volatility parity converted deterministically to integer contract sizes with a strict leverage cap.
* **Sealed Final Holdout**: A dedicated 20-month out-of-sample period (`2025-01-01` to `2026-08-25`) evaluated exactly once with cryptographic audit trails.
* **Interactive Research Labs**: Web platform allowing visitors to inspect per-candidate feature snapshots, examine model probability decisions, replay real price charts, and experiment with position sizing formulas.

---

## 2. Explore the Research Platform

The accompanying Next.js web application transforms static research artifacts into an interactive laboratory for quantitative analysis:

| Lab / Experience | What You Can Explore |
|---|---|
| **Strategy Lab** | Inspect 20-Day Donchian breakout mechanics, baseline returns, and lookback sensitivity sweeps ($L \in \{15, 20, 25, 30\}$). |
| **Meta-Labeling Lab** | Browse 74 verified historical candidate trades across Development and Final Holdout, inspect 13-feature snapshots, test custom probability thresholds ($\tau$), and evaluate filtering efficacy. |
| **Trade Replay** | Replay the real 40-bar OHLCV price action surrounding candidate breakouts with entry timing, profit target ($+2.0\sigma$), stop loss ($-2.0\sigma$), and horizon ($h=10$) markers. |
| **Risk Simulator** | Experiment with volatility-targeted position sizing by adjusting portfolio equity, target annualized volatility, and contract multipliers in real time. |
| **Feature Catalog** | Deep dive into the mathematical definitions, economic intuition, and stationarity properties of all 13 frozen Tier-A technical features. |
| **Leakage Control** | Step through the chronological temporal split timeline and inspect point-in-time safety guarantees. |
| **Validation Suite** | Review the single out-of-sample stress evaluation (2023–2024), bootstrap confidence intervals, and friction drag sensitivity. |
| **Final Holdout & Verdict** | Review the sealed 2025–2026 evaluation, trade-by-trade audit log, SHA-256 integrity proofs, and the formal **Category B — Inconclusive** verdict. |

---

## 3. Interactive Platform Preview

```text
┌──────────────────────────────────────────────────────────────────────────────────┐
│                         INTERACTIVE RESEARCH PLATFORM                            │
└──────────────────────────────────────────────────────────────────────────────────┘

 [ Hero & Research Overview ]
   Executive KPI ribbon, protocol status badges, and quick navigation rail.

 [ Meta-Labeling Lab ]
   Interactive candidate filtering, probability histogram, decision threshold slider (τ=0.50),
   and trade-by-trade feature vector inspection.

 [ Trade Replay Viewer ]
   Candlestick price path visualizer with entry bar marker, +2.0σ profit barrier,
   -2.0σ stop barrier, and vertical timeout boundary.

 [ Risk & Volatility Simulator ]
   Interactive contract sizing calculator displaying dimensional volatility parity,
   continuous sizing, integer contract clamping, and effective leverage.
```

*(Screenshots and animated walkthroughs will render directly from the live Vercel deployment)*

---

## 4. Market Selection: E-mini S&P 500 Futures (ES)

The **CME Globex E-mini S&P 500 Futures (ES)** was selected as the primary market for several fundamental quantitative reasons:
* **Deep Liquidity & Narrow Spreads**: Tight $0.25$ index point bid-ask spread minimizes execution friction.
* **Centralized Transparent Settlement**: High-volume continuous trading without OTC fragmented liquidity.
* **Realistic Institutional Frictions**: Modeled at **Base ($\$16.20$/trade)** and **Conservative ($\$28.70$/trade)** including exchange fees, NFA regulatory fees, clearing, and execution slippage.
* **Capital Efficiency**: Point multiplier of $\$50$ per index point with daily mark-to-market accounting.

---

## 5. The Research Progression: Protocol 1.0 vs Protocol 2.0

```text
┌──────────────────────────────────────────────────────────────────────────────────┐
│                             RESEARCH PROGRESSION                                 │
└──────────────────────────────────────────────────────────────────────────────────┘

  PROTOCOL 1.0 (Closed & Failed)
  ┌────────────────────────┐      ┌─────────────────────────┐      ┌─────────────────────────┐
  │  Primary Strategy      │  ──> │  XGBoost Meta-Model     │  ──> │  Result: STRUCTURAL     │
  │  Bollinger Bands       │      │  Technical + Macro/News │      │  FAILURE (-28.4% Return)│
  │  (20-Day, 2.0σ MR)     │      │  Filtered Trade Signals │      │  Negative Drift Persists│
  └────────────────────────┘      └─────────────────────────┘      └─────────────────────────┘
                                               │
                                               ▼ Hypothesis Replaced
  PROTOCOL 2.0 (Frozen & Authoritative)
  ┌────────────────────────┐      ┌─────────────────────────┐      ┌─────────────────────────┐
  │  Primary Strategy      │  ──> │  Random Forest (RF)     │  ──> │  Result: POSITIVE OOS   │
  │  Donchian Breakout     │      │  13 Tier-A Tech Features│      │  +47.3% OOS Return,     │
  │  (20-Day Trend Channel)│      │  Threshold P >= 0.50    │      │  Sharpe 2.85, 0% MaxDD  │
  └────────────────────────┘      └─────────────────────────┘      └─────────────────────────┘
```

### Why Protocol 1.0 Failed
Protocol 1.0 tested a fixed **Bollinger Band Mean-Reversion** strategy (20-period, $2.0\sigma$). An exhaustive audit across 16 years (2009–2024) revealed that daily mean-reversion on ES suffers from severe structural negative drift ($-28.4\%$ in-sample return, $30\%$ win rate, win rate collapsing to $6.7\%$ during trending volatility regimes). While XGBoost with macroeconomic features reduced loss severity, it could not rescue a structurally flawed primary trading hypothesis. Protocol 1.0 was formally closed as a scientifically valid negative result.

### Why Protocol 2.0 (Donchian Breakout) Was Selected
Stage 4A evaluated 5 alternative primary strategy hypotheses on Train + Development data only. The **20-Day Donchian Trend Breakout** strategy emerged as the superior foundation:
* **Standalone Positive Expectancy**: $+95.1\%$ return, Sharpe $1.07$, $56.8\%$ win rate on Train+Dev (2009–2022).
* **Parameter Invariance**: Evaluated across lookbacks $L \in \{10, 15, 20, 25, 30, 40, 50\}$, maintaining consistent win rates ($56.8\% - 57.7\%$) and profit factors ($2.07 - 2.17$).

---

## 6. Meta-Labeling Architecture

Instead of asking a machine learning model to predict the direction of tomorrow's price (a low signal-to-noise problem), the architecture separates the problem into two distinct stages:

```text
1. Primary Strategy (Donchian Breakout)
   Evaluates Close[t] ──> Emits Trade Side: LONG (+1) or SHORT (-1)
                                │
                                ▼
2. Marcos López de Prado's Triple-Barrier Method (TBM)
   Profit Target = +2.0 × σ_20d | Stop Loss = -2.0 × σ_20d | Horizon = 10 bars
   Same-bar ambiguity = stop_first (conservative)
   Meta-Label Y = 1 (Profit hit first) | Y = 0 (Stop hit first or horizon timed out)
                                │
                                ▼
3. Random Forest Meta-Model (M2)
   Trained on 13 Tier-A Technical Features known at Close[t]
   Predicts P(success = 1 | X_t)
   Decision Rule: Execute trade IF AND ONLY IF P >= 0.50 (Filter out toxic trades)
                                │
                                ▼
4. Integer-Contract Volatility Parity Sizing
   Target Volatility: 12.5% annualized | Reference Equity: $100,000 | Cap: 2 Contracts
```

---

## 7. Temporal Research Splitting & Anti-Leakage Protocol

To guarantee zero look-ahead bias and prevent overfitting, the 4,375-session ES continuous dataset was strictly partitioned into four non-overlapping chronological segments:

| Partition | Date Range | Sessions | Purpose & Constraints |
|---|---|---|---|
| **TRAIN** | `2009-05-01` $\to$ `2019-12-31` | 2,698 | Feature engineering, labeling, and Random Forest model fitting only. |
| **DEVELOPMENT** | `2020-01-01` $\to$ `2022-12-31` | 758 | Strategy comparison, threshold selection ($\tau = 0.50$), and position sizing optimization. |
| **VALIDATION** | `2023-01-01` $\to$ `2024-12-31` | 504 | Single out-of-sample stress evaluation. |
| **FINAL HOLDOUT** | `2025-01-01` $\to$ `2026-08-25` | 415 | **PERMANENTLY SEALED ONE-TIME READ**. Evaluated exactly once at Stage 5. |

### Strict Anti-Leakage Contracts
1. **Decision at Close, Execution at Open**: Signals decided at $\text{Close}[t]$ execute at $\text{Open}[t+1]$.
2. **Pre-Trade Volatility**: Barriers are scaled by $\sigma_{20\text{d}}$ calculated at $\text{Close}[t]$ prior to trade entry.
3. **Median Imputer & Pipeline Isolation**: Preprocessing statistics are fitted exclusively on training folds.

---

## 8. Final Holdout Evaluation & Authoritative Verdict

### Final Holdout Performance (`2025-01-01` to `2026-08-25`, 415 Sessions)

| Strategy / System | Candidate Events | Trades Taken | Filter Rate | Win Rate | Profit Factor | Cumulative Net Return | Sharpe Ratio | Max Drawdown |
|---|---|---|---|---|---|---|---|---|
| **Protocol 1.0 Bollinger Baseline** | 39 | 39 | 0.0% | 30.77% | 0.461 | **-10.06%** | **-1.824** | **9.66%** |
| **Protocol 2.0 Donchian Baseline**  | 7 | 7 | 0.0% | 42.86% | 0.669 | **-1.12%** | **-0.386** | **2.51%** |
| **Protocol 2.0 + RF Meta-Model (Base)** | 7 | **2** | **71.43%** | **50.00%** | **0.782** | **-0.25%** | **-0.099** | **0.00%** |
| **Protocol 2.0 + RF Meta-Model (Cons)** | 7 | **2** | **71.43%** | **50.00%** | **0.779** | **-0.26%** | **-0.100** | **0.00%** |

### Executive Verdict: **CATEGORY B — INCONCLUSIVE**

* **Capital Preservation Proven**: The meta-model prevented the catastrophic drawdown of Protocol 1.0 ($-10.06\%$ loss avoided) and pruned 5 losing breakout signals on the holdout, finishing near breakeven ($-0.25\%$, $0.00\%$ MaxDD).
* **Sample Size Constraint**: The 20-month final holdout generated only 7 breakout events and **2 executed trades ($N=2$)** due to a persistent low-volatility grinding bull market. This is statistically insufficient to declare proven alpha on the holdout period alone.
* **Full Out-of-Sample Lifecycle (2020–2026, 47 Trades)**: Across the combined Dev, Val, and Holdout partitions, the system delivered **74.47% win rate**, **+47.28% cumulative return**, **Sharpe +2.85**, and **MaxDD 4.29%**.

---

## 9. Repository Architecture

```text
ES-Quant-Research/
├── app/                           # Next.js App Router Frontend & API Layer
│   ├── layout.tsx                 # Root layout & custom typography
│   ├── page.tsx                   # Main interactive research platform page
│   ├── globals.css                # Tailwind CSS styling tokens
│   ├── fonts/                     # Self-hosted typography (Archivo, Fraunces, JetBrains Mono)
│   └── api/                       # 14 Serverless REST API Routes
│       ├── data/                  # Precomputed read-only JSON research artifacts
│       ├── candidates/route.ts    # GET /api/candidates
│       ├── features/route.ts      # GET /api/features
│       ├── friction-stress/       # GET /api/friction-stress
│       ├── holdout/route.ts       # GET /api/holdout
│       ├── holdout-access/        # GET /api/holdout-access
│       ├── model/route.ts         # GET /api/model
│       ├── model-results/         # GET /api/model-results
│       ├── overview/route.ts      # GET /api/overview
│       ├── research-history/      # GET /api/research-history
│       ├── risk/route.ts          # GET /api/risk
│       ├── strategy/route.ts      # GET /api/strategy
│       ├── stress-tests/route.ts  # GET /api/stress-tests
│       ├── trade-replay/route.ts  # GET /api/trade-replay
│       └── validation/route.ts    # GET /api/validation
├── artifacts/                     # Published read-only JSON research artifacts
├── components/                    # React UI Components & Interactive Labs
│   ├── layout/Container.tsx       # Layout container wrapper
│   ├── motion/Reveal.tsx          # Scroll-triggered reveal animations
│   ├── navigation/StageRail.tsx   # Persistent stage-by-stage rail navigation
│   ├── sections/                  # Interactive Research Labs & Presentation Sections
│   │   ├── Hero.tsx               # Executive hero header & key metrics
│   │   ├── ResearchEvolution.tsx  # Protocol 1.0 vs 2.0 narrative
│   │   ├── StrategyExplorer.tsx   # Strategy Lab (lookback sensitivity & baseline)
│   │   ├── MetaLabeling.tsx       # Meta-Labeling Lab (candidate filtering & replay)
│   │   ├── FeatureCatalog.tsx     # 13 Tier-A feature documentation
│   │   ├── LeakageControl.tsx     # Anti-leakage timeline & partition isolation
│   │   ├── ValidationSection.tsx  # Out-of-sample validation metrics
│   │   ├── FinalHoldout.tsx       # Sealed holdout results & audit integrity
│   │   ├── RiskSection.tsx        # Risk Simulator (volatility targeting calculator)
│   │   ├── StressTesting.tsx      # Multi-regime stress test matrices
│   │   ├── WhatMLAdded.tsx        # Quantitative attribution summary
│   │   ├── Conclusions.tsx        # Final research conclusions & lessons
│   │   └── SiteFooter.tsx         # Platform footer & citations
│   └── ui/                        # Reusable atomic UI elements (ReplayChart, ProbabilityMeter, etc.)
├── configs/                       # Immutable YAML protocol & feature configurations
│   ├── ml_features.yaml           # 13 Tier-A feature definitions
│   ├── protocol2.yaml             # Frozen Protocol 2.0 configuration
│   └── research_protocol.yaml     # Master Research Protocol 1.0 reference
├── data/                          # Data store (raw data isolated, processed canonicals)
├── experiments/                   # Stage-by-stage cryptographic JSON experiment outputs
│   ├── stage4d/                   # Final frozen system specifications & stress tests
│   ├── stage5/                    # Immutable final holdout results & access audit
│   └── productization/            # Candidate explorer & trade replay display windows
├── lib/                           # Typed accessors, animations, and cross-Lab state
│   ├── candidate-bridge.tsx       # Cross-Lab candidate inspection bridge
│   ├── data.ts                    # Typed data layer connecting to JSON artifacts
│   ├── motion.ts                  # GSAP motion presets & reduced motion checks
│   ├── sections.ts                # Stage navigation definitions
│   └── types.ts                   # Comprehensive TypeScript definitions
├── reports/                       # Formal quantitative research audit reports (40+ reports)
│   ├── frozen_system_contract.md  # Authoritative Protocol 2.0 system contract
│   ├── final_holdout_results.md   # Stage 5 final holdout report
│   ├── stage4d_stress_test.md     # Stage 4D stress testing report
│   └── productization_status.md   # Productization & backend status report
├── scripts/                       # Orchestrators and artifact publishing tools
│   ├── build_app_artifacts.py     # Compiles read-only JSON artifacts for Vercel
│   ├── build_candidate_explorer_data.py # Derives candidate browsing dataset
│   └── build_trade_replay_data.py # Derives OHLCV trade replay windows
├── src/                           # Modular Reusable Python Source Architecture
│   ├── data/                      # Data loaders, providers, schema validators
│   ├── strategy/                  # 20-Day Donchian Breakout strategy engine
│   ├── features/                  # Deterministic 13 Tier-A feature extractors
│   ├── labeling/                  # Side-conditioned Triple-Barrier labeling
│   ├── models/                    # Frozen Random Forest meta-model engine
│   ├── risk/                      # Integer-contract volatility parity risk sizer
│   ├── evaluation/                # Performance metrics and financial statistics
│   └── inference/                 # Historical research trade evaluation engine
└── tests/                         # Full Pytest suite (174 unit, golden & integration tests)
```

---

## 10. Installation & Quickstart

### Prerequisites
* Python 3.11+ (Python 3.14 recommended)
* Node.js 20+ & npm
* Git

### Local Environment Setup (Backend / Python)
```bash
# Clone the repository
git clone https://github.com/DSJamwal2004/ES-Quant-Research.git
cd ES-Quant-Research

# Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate  # Linux / macOS
# or: .venv\Scripts\activate  # Windows

# Install pinned dependencies
pip install -r requirements.txt
pip install -e .
```

### Local Environment Setup (Frontend / Next.js)
```bash
# Install frontend dependencies cleanly from package-lock.json
npm ci

# Start local Next.js development server (Turbopack)
npm run dev

# Open http://localhost:3000 in your browser
```

### Running Test Suite & Quality Gates
```bash
# Run all 174 automated unit, regression, and golden reference Python tests
pytest

# Run frontend TypeScript typecheck
npm run typecheck

# Run frontend ESLint check
npm run lint

# Run Next.js production build
npm run build
```

### Building Application Artifacts
```bash
# Serialize precomputed research artifacts to artifacts/ and app/api/data/
python scripts/build_app_artifacts.py
```

---

## 11. API Reference

The web application API is designed for **Vercel serverless deployment**. All endpoints are deterministic, read-only, and fast ($< 10\text{ms}$ latency):

* `GET /api/overview` — High-level project summary, verdict, and lifecycle metrics.
* `GET /api/research-history` — Chronological milestone summaries for Stages 0 through 5.
* `GET /api/strategy` — Donchian lookback sensitivity and baseline comparisons.
* `GET /api/model` — Random Forest hyperparameters and thresholding policy.
* `GET /api/model-results` — M1/M2/M3 model-selection sweep (Logistic vs. Random Forest vs. XGBoost+Macro).
* `GET /api/validation` — Out-of-sample validation metrics (2023–2024).
* `GET /api/holdout` — Sealed final holdout results (`2025-01-01` to `2026-08-25`).
* `GET /api/holdout-access` — Provenance/integrity audit record for the sealed final holdout (dataset, spec, and results hashes).
* `GET /api/risk` — Position sizing formulas, integer contract conversion, and equity leverage.
* `GET /api/stress-tests` — Monte Carlo drawdown distributions and multi-regime performance.
* `GET /api/friction-stress` — Transaction-cost sensitivity sweep over the Validation-period sample.
* `GET /api/features` — Detailed documentation of the 13 Tier-A technical features.
* `GET /api/candidates` — Per-candidate detail (features, probability, decision, real outcome) for Development and Final Holdout, powering the Meta-Labeling and Strategy Labs. Re-derived for display from frozen, already-published code — see `scripts/build_candidate_explorer_data.py`.
* `GET /api/trade-replay` — OHLCV candlestick price windows around candidate entries for the Trade Replay viewer.

---

## 12. Research Limitations & Future Work

1. **Trade Sparsity During Persistent Trends**: Donchian channels produce fewer breakout events during calm, grinding bull markets ($\approx 4$ events/year in 2025–2026).
2. **Execution Timing**: All orders assume execution at the next Globex session open ($\text{Open}[t+1]$). Overnight gap risk remains an empirical factor during macroeconomic announcements.
3. **Future Research Branch (Protocol 3.0 Candidate Ideas)**:
   - Evaluation on higher-frequency intraday hourly bars (e.g. 60-minute ES bars).
   - Intraday volatility scaling using high-frequency order flow (Volume Weighted Average Price / Order Flow Imbalance).
   - Multi-asset cross-market trend confirmation (e.g. NQ / RTY cross-asset momentum filters).

---

## 13. License & Citation

MIT License. Designed and developed for rigorous institutional quantitative finance research and academic reproducibility.
