# ES-Quant-Research

**A leakage-controlled research platform for systematic E-mini S&P 500 futures (ES) strategies, with walk-forward meta-labeling.**

> ### ⚠ Data provenance: read this first
> The 2009–2026 "ES" price history used by every published result in this repository (`data/processed/es_daily_canonical_full.parquet`) is **synthetic**. `scripts/build_full_pipeline.py` generated it as a seeded random walk through hand-picked anchor prices, with 41 real QuantConnect sessions spliced in. The macro (VIX/curve/Fed funds) and news-sentiment features are also synthetic.
>
> Earlier versions of this README and site presented these results as real-market evidence. **That was wrong.**
>
> - The figures in `experiments/`, `reports/` and the research narrative document the research *method*. They say nothing about the ES market.
> - The platform now labels every dataset and result with its provenance, and detects these synthetic-data signatures automatically.
>
> See [PROJECT_AUDIT.md](PROJECT_AUDIT.md) and [DATA_QUALITY_AUDIT.md](DATA_QUALITY_AUDIT.md).

---

## What it does

| Capability | Where |
|---|---|
| **Research Lab** (`/lab`): configure, run, persist, re-run and compare experiments | `components/lab/*`, `src/api/app.py` |
| 20-day Donchian breakout primary strategy (decision at Close[t], entry at Open[t+1]) | `src/backtesting/portfolio.py`, `src/strategy/donchian.py` |
| Triple-barrier exits (±k·σ, horizon, conservative same-bar policy, **gap-aware stop fills**) | `src/backtesting/portfolio.py`, `src/labeling/triple_barrier.py` |
| Integer-contract volatility-target sizing (floored, never exceeds target) | `src/backtesting/portfolio.py` |
| **Daily mark-to-market** single-position backtest with per-fill costs and slippage | `src/backtesting/portfolio.py` |
| One tested metrics library: Sharpe, Sortino, CAGR, MaxDD (incl. initial equity), Calmar, VaR/CVaR, beta/alpha/IR vs buy-and-hold, trade stats. Undefined values reported as **n/a with a reason** | `src/evaluation/performance.py` |
| **Walk-forward Random Forest meta-filter**: expanding window, trains only on outcomes resolved before each refit; OOS AUC, Brier skill, calibration | `src/models/walk_forward.py` |
| Data-quality engine: extreme returns, **splice detection**, stale prices, calendar gaps, constant-volatility (synthetic) signature | `src/data/quality.py` |
| Dataset registry with provenance, licence, adjustment and SHA-256. Importer for FirstRate / QuantConnect / Databento / generic CSV, with optional CME-session resampling | `src/data/registry.py` |
| Experiment store (SQLite + migrations) with full reproducibility record: config, dataset hash, git commit, library versions, seed | `src/store/`, `src/research/runner.py` |
| Research narrative (`/`): the original Protocol 1 → 2 story, now provenance-labelled | `app/(narrative)/`, `components/sections/*` |

What it deliberately does **not** do: live trading, broker connectivity, or LLM-generated analysis (see [ARCHITECTURE_DECISIONS.md](ARCHITECTURE_DECISIONS.md), ADR-008).

## Quick start (Windows PowerShell; use `source .venv/bin/activate` on macOS/Linux)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
npm ci
```

Start the research API (port 8000). Built-in datasets are registered on first start.

```powershell
.venv\Scripts\uvicorn src.api.app:app --port 8000
```

In a second terminal, start the web app (port 3000) and open http://localhost:3000/lab.

```powershell
npm run dev
```

## Using real market data

No licensed full-history ES data ships with the repo, and vendor data must never be committed. Import your own export:

```powershell
python -m src.data.registry import C:\data\ES_continuous_1day_ratio.csv --id es-daily-firstrate --name "ES continuous daily (FirstRate, ratio-adjusted)" --provider "FirstRate Data" --adjustment ratio
```

- Intraday exports: add `--resample-daily` to aggregate them into CME Globex sessions (18:00–17:00 ET).
- Prefer **ratio-adjusted** or unadjusted continuous series. Absolute (difference) back-adjustment distorts percentage returns, and the importer warns about it.
- The imported dataset appears in the Lab with its quality report.

Provider notes are in [DATA_QUALITY_AUDIT.md §5](DATA_QUALITY_AUDIT.md).

## Methodology and conventions

- **Timing:**
  - Signals and position sizes are decided from data up to Close[t].
  - Entries fill at Open[t+1] plus slippage.
  - Barriers are set from the actual fill and σ_t.
  - Bars after entry that open beyond a barrier fill at the open.
  - When a bar touches both barriers, the stop is assumed to be hit first.
- **One position at a time:** signals while in a position are skipped and counted.
- **Metrics:**
  - Computed from daily account equity, 252 periods per year, with an explicit risk-free rate (default 0).
  - Sortino downside deviation is taken over all days.
  - Max drawdown includes the initial equity as a peak.
  - Formulas are in [QUANTITATIVE_AUDIT.md §6](QUANTITATIVE_AUDIT.md).
- **ML:** the meta-filter only ever sees labels whose outcome had resolved before the refit bar. Classification skill (AUC/Brier) is reported separately from economic value. Judge the filter by comparing runs with it on and off.
- **Validation discipline:** for real-data research, pre-register your evaluation window and do not tune on it. The historical Protocol 2 "2020–2026 lifecycle" figure mixes the Development partition, which was used for selection, with out-of-sample data (audit finding C-3).

## Quality gates

```powershell
pytest
```

```powershell
npm run typecheck
```

```powershell
npm run lint
```

```powershell
npm run build
```

Results are in [TEST_REPORT.md](TEST_REPORT.md).

## API

FastAPI. Interactive docs are at http://127.0.0.1:8000/api/docs. The browser calls it through the same-origin proxy `/engine/*`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | status, engine version |
| GET | `/api/datasets`, `/api/datasets/{id}` | registry and quality report |
| GET | `/api/datasets/{id}/bars` | OHLCV (range filter, downsampled) |
| POST | `/api/experiments` | run and persist an experiment (bearer token if configured) |
| GET | `/api/experiments`, `/api/experiments/{id}` | history, full result |
| POST | `/api/experiments/{id}/rerun` | reproduce; refuses if the dataset hash changed |
| DELETE | `/api/experiments/{id}` | delete |
| GET | `/api/experiments/{id}/trades.csv`, `/equity.csv` | exports |
| GET | `/api/compare?ids=a,b` | side-by-side metrics and growth curves |

The legacy read-only narrative endpoints (`/api/overview`, `/api/holdout`, …) are still served by Next.js from `app/api/data/*.json`. Each now carries a `data_provenance` block.

## Repository map

```
app/(narrative)/     research narrative page (static artifacts, provenance banner)
app/lab/             Research Lab page
app/engine/          server-side proxy to the research API
components/lab/      workspace UI (config, charts, metrics, trades, ML, quality, history, compare)
src/api/             FastAPI app
src/backtesting/     portfolio.py (new engine), engine.py (legacy, fixed)
src/evaluation/      performance.py (authoritative), metrics.py (legacy, fixed)
src/data/            registry, importer, quality checks, validation, providers
src/models/          walk_forward.py, frozen RF, baselines
src/research/        experiment runner and reproducibility
src/store/           SQLite connection and migrations
scripts/             historical stage pipelines (synthetic data; kept for reproducibility)
reports/, experiments/   historical stage outputs (synthetic data)
```

## Documentation

- Audit and status: [PROJECT_AUDIT](PROJECT_AUDIT.md) · [PROJECT_STATUS](PROJECT_STATUS.md) · [RISK_REGISTER](RISK_REGISTER.md)
- Domain audits: [QUANTITATIVE_AUDIT](QUANTITATIVE_AUDIT.md) · [DATA_QUALITY_AUDIT](DATA_QUALITY_AUDIT.md) · [DATABASE_AUDIT](DATABASE_AUDIT.md)
- Design: [ARCHITECTURE_OVERVIEW](ARCHITECTURE_OVERVIEW.md) · [ARCHITECTURE_DECISIONS](ARCHITECTURE_DECISIONS.md) · [IMPLEMENTATION_PLAN](IMPLEMENTATION_PLAN.md)
- Operations: [TEST_REPORT](TEST_REPORT.md) · [DEPLOYMENT](DEPLOYMENT.md)

## Limitations

- **No real full-history data in the repo.** Every bundled long dataset is synthetic. Real samples (41 and 12 sessions) are too short to backtest meaningfully.
- **Daily bars only in the engine.** Intraday data must be resampled to sessions.
- **Single-user.** There are no accounts or per-user isolation.
- **Fixed costs.** Commission and slippage are fixed per fill. There is no market-impact model or roll-cost model; continuous back-adjusted series are assumed.
- **Historical risk metrics do not predict future risk.** Nothing here is investment advice.

MIT License.
