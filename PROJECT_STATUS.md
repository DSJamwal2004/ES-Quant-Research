# PROJECT_STATUS.md

_Last updated: 2026-12-14 · branch `platform/research-engine`_

## Summary

The audit found that the project's "real ES 2009–2026" results were computed on synthetic data (C-1), with several metric bugs on top (H-1..H-6). This pass did four things:

- corrected provenance everywhere,
- replaced the trade-list evaluator with a tested daily mark-to-market engine,
- added a leakage-free walk-forward ML filter, data-quality forensics, a dataset registry and importer, and an experiment store,
- built an interactive Research Lab on a FastAPI service.

The original narrative site is preserved and clearly labelled.

## Capability matrix

| Capability | Status | Evidence |
|---|---|---|
| Provenance tracking (datasets, experiments, artifacts, UI) | ✅ Done | Sidecars, `data/PROVENANCE.md`, `data_provenance` in every artifact, banners, badges |
| Data-quality diagnostics (splice, extreme moves, constant vol, stale, calendar) | ✅ Done | Detects all three synthetic signatures (`tests/test_api.py::test_health_and_datasets`) |
| Daily MTM portfolio backtester (gap-aware fills, single position, integer sizing, costs) | ✅ Done | `tests/test_portfolio_backtest.py` (exact P&L, gap stops, ambiguity, no-look-ahead) |
| Metrics library with undefined handling | ✅ Done | `tests/test_performance.py` (hand-computed references) |
| Legacy metric bug fixes (drawdown, Sortino, sentinels) | ✅ Done | Regression tests in `test_performance.py` |
| Walk-forward meta-labeling filter + OOS diagnostics | ✅ Done | `tests/test_walk_forward.py` (purge property and future-perturbation invariance) |
| Experiment registry: run, persist, re-run (bit-identical), compare, export, delete | ✅ Done | `tests/test_api.py`, verified in browser |
| Research Lab UI (`/lab`), responsive | ✅ Done | Verified at desktop and 375 px. No console errors |
| Dataset importer (FirstRate / QuantConnect / Databento / generic, CME-session resampling) | ✅ Done (CLI) | FirstRate 1h sample imported and resampled |
| Real full-history ES research | ⛔ **Blocked** | Needs licensed data from the owner (DATA_QUALITY_AUDIT §5) |
| Re-validation of Protocol 2 on real data | ⛔ Blocked | Depends on the item above. Must be a new protocol version with a pre-registered holdout |
| API container image | ✅ Built and run locally | Docker 29.10.1: healthy, non-root, 401 without token, run/rerun reproduce native results (TEST_REPORT §4) |
| CI workflow | ⚠ Written, **not run** | Requires pushing to GitHub (not done without approval) |
| LLM research assistant | ⏸ Deferred | ADR-008: needs an API key and a cost decision |
| Multi-user auth / isolation | ⏸ Deferred | Single-researcher design. Token-protected writes and read-only mode exist |
| Production deployment | ⏸ Not performed | Needs owner approval and accounts (DEPLOYMENT.md) |

## Owner decisions needed

1. **Licensed data:** which provider and budget for a full ES history (FirstRate one-off purchase is the cheapest credible option).
2. **R-02:** whether to purge the committed 41-row QuantConnect parquet from git history. It may breach vendor redistribution terms.
3. **Narrative:** keep the synthetic-data narrative (labelled) or retire it once real-data results exist.
4. **Deployment:** target host for the API, and whether the public lab should be read-only.
