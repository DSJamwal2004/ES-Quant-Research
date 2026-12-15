# ARCHITECTURE_OVERVIEW.md

## Before (as audited)

```
scripts/*.py ──(pandas, sklearn)──► experiments/*.json ──copy──► app/api/data/*.json ──► Next.js static pages
      ▲
data/processed/*.parquet  (synthetic full history; see C-1)
```

This is a one-way, offline pipeline. The web app cannot compute anything.

## After (this pass)

```
                 ┌───────────────────────── Next.js 16 (app router) ─────────────────────────┐
 Browser ───────►│  /      research narrative (frozen artifacts, provenance-labelled)        │
                 │  /lab   Research Workspace (client)  ── fetch /engine/* ──┐               │
                 └────────────────────────────────────────────────────────────┼──────────────┘
                                                     next.config rewrite      │
                                                                              ▼
                 ┌──────────────────── Research API (FastAPI, Python) ─────────────────────────┐
                 │ src/api/app.py   validation (pydantic) · optional bearer auth · CORS · limits │
                 │   ├─ datasets  → src/data/registry.py · src/data/quality.py                 │
                 │   └─ experiments → src/research/runner.py                                    │
                 │           ├─ src/strategy/donchian.py           (signals @ Close[t])         │
                 │           ├─ src/labeling/triple_barrier.py     (training labels)            │
                 │           ├─ src/models/walk_forward.py         (expanding RF, purged)       │
                 │           ├─ src/risk/sizing.py                 (integer vol-target)         │
                 │           ├─ src/backtesting/portfolio.py       (daily MTM, gap-aware fills) │
                 │           └─ src/evaluation/performance.py      (single metrics library)     │
                 │ src/store/ (SQLite + SQL migrations): datasets · experiments · results       │
                 └──────────────────────────────────────────────────────────────────────────────┘
                                   │ reads
                                   ▼
                 data/processed/*.parquet + *.provenance.json  (market data; raw vendor files gitignored)
```

## Responsibilities

| Layer | Owns | Must not |
|---|---|---|
| `src/data` | Loading, importing, validating, quality reports, provenance | Make research decisions |
| `src/strategy`, `src/labeling`, `src/features` | Causal signal, label and feature definitions | Touch execution or costs |
| `src/backtesting/portfolio.py` | Execution timing, fills, positions, cash/equity, costs | Compute summary statistics |
| `src/evaluation/performance.py` | All performance statistics | Know about strategies |
| `src/models` | ML fitting and prediction with temporal discipline | Use future labels |
| `src/research` | Experiment orchestration and reproducibility metadata | Do HTTP |
| `src/store` | Persistence and migrations | Contain business logic |
| `src/api` | HTTP, validation, auth, serialisation | Contain quant logic |
| Next.js | Presentation and interaction | Recompute research metrics |

## Computation model

Daily ES experiments (~4.4k bars, ≤ ~20 walk-forward refits) complete in well under 2 s in-process, so they run synchronously in the request. The API enforces a timeout-friendly cap: max date span and max refits. Intraday data or parameter sweeps would move to a job queue (ADR-005).

See ARCHITECTURE_DECISIONS.md for the rationale behind each choice.
