# IMPLEMENTATION_PLAN.md

Product direction, preserved from the original: **a leakage-controlled research environment for systematic ES futures strategies with meta-labeling**. The plan turns the frozen narrative site into a working research platform. It fixes the data-integrity and metric defects first, because nothing built on top is credible otherwise.

Priorities follow severity: **P0 = correctness/integrity, P1 = core platform, P2 = experience, P3 = later.**

## P0 — Integrity and correctness

1. **Provenance correction (C-1, C-2).**
   - Relabel the synthetic raw and processed sidecars (`provenance: synthetic`, with an honest generator description). Add `data/PROVENANCE.md`.
   - Add a site-wide provenance banner. Replace the "Real ES data 2009–2026" hero stat. Correct the README claims.
   - Stamp `data_provenance` into the API artifacts.
2. **One metrics library (H-1..H-5).** Add `src/evaluation/performance.py`: daily-equity metrics with undefined → `None` + reason. Fix the drawdown starting-equity bug and the fabricated Sortino in the legacy modules, and keep them as thin compatibility wrappers.
3. **Portfolio backtester (H-5, H-6, M-1).** Add `src/backtesting/portfolio.py`:
   - single position at a time,
   - entry at Open[t+1],
   - triple-barrier exits with gap-aware fills (a stop gapped through fills at the open),
   - integer-contract vol-target sizing,
   - USD costs per contract,
   - daily mark-to-market equity,
   - buy-and-hold benchmark.
4. **Walk-forward meta-filter (M-2, C-3).** An optional RF meta-model retrained on an expanding window. It trains only on events whose label horizon closed **before** the decision date (purge by construction). It reports OOS AUC, Brier, base rate and the filtered-vs-unfiltered result.
5. **Data quality engine (H-8).** Add `src/data/quality.py` (extreme returns, splices, stale prices, calendar, vol signature).

## P1 — Platform

6. **Store.** SQLite plus migrations (`src/store/`): datasets, experiments, results, reproducibility metadata.
7. **Dataset registry and importer.**
   - Register the synthetic dataset (flagged) and the real QuantConnect and FirstRate samples present locally.
   - Add a CLI importer for licensed CSV exports (generic, FirstRate, QuantConnect, Databento CSV).
8. **Research API.** A FastAPI service (`src/api/`):
   - datasets, quality, bars (range-filtered),
   - experiments (run/list/get/rerun/compare/export CSV),
   - health.
   - Pydantic validation and an optional bearer token for writes.
   - Daily runs execute in-process (<1 s). Long jobs are documented as a future worker queue.
9. **Research Workspace UI** (`/lab`):
   - dataset picker with provenance and quality,
   - strategy, labeling, cost, sizing and meta-filter parameters,
   - run with progress and error states,
   - metrics grid with n/a reasons,
   - equity vs benchmark, drawdown, and price with trade markers,
   - trades table and CSV export,
   - experiment history, re-run and side-by-side comparison.
   - The Next.js `/engine/*` rewrite proxies to the API (no CORS, no secrets in the client).

## P2 — Experience and operations

10. Navigation between the narrative (`/`) and the workspace (`/lab`), with responsive layouts (a stacked mobile layout for the workspace).
11. Tests: metric reference values, backtester known-outcome paths, look-ahead perturbation test, quality detectors, store and API integration.
12. Docs: README, ARCHITECTURE_DECISIONS, TEST_REPORT, DEPLOYMENT, `.env.example`. Dockerfile for the API and a CI workflow.

## P3 — Deferred (needs owner input, credentials or spend)

- Licensed full-history ES data purchase or import (FirstRate/Databento). Then re-run Protocol 2 on real data **as a new protocol version**. The old holdout is not "unsealed".
- LLM research assistant (provider abstraction grounded on stored experiment results). Needs an API key and a cost decision.
- Multi-user auth, hosted Postgres, background worker queue, public deployment.

## Sequencing actually executed this pass

P0.1 → P0.2 → P0.3 → P0.5 → P0.4 → P1.6 → P1.7 → P1.8 → P1.9 → P2.10–12. Each step ends with its tests passing. Results are recorded in TEST_REPORT.md and PROJECT_STATUS.md.
