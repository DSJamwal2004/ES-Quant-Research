# TEST_REPORT.md

_Run date: 2026-12-14 · branch `platform/research-engine` (uncommitted working tree on top of `7dd2735`)_

**Environment:** Windows 11, Python 3.14.0 (`.venv`), Node 24.11.1, Next.js 16.

## 1. Automated tests

| Suite | Command | Result |
|---|---|---|
| Full Python suite (baseline before changes) | `.venv/Scripts/python -m pytest -q` | 174 passed |
| Full Python suite (after changes) | same | **211 passed**, 1 warning (Starlette/httpx deprecation, harmless) |
| Lean API dependency set (clean venv built from `requirements-api.txt` + pytest + httpx) | `pytest tests/test_api.py tests/test_performance.py tests/test_portfolio_backtest.py tests/test_walk_forward.py` | **37 passed** (after the fix below) |
| TypeScript | `npm run typecheck` | clean |
| ESLint | `npm run lint` | clean |
| Production build | `npm run build` | OK. Routes include `/`, `/lab`, `/engine/[...path]` |

### Defect found by the lean-venv check (fixed)

`src/models/__init__.py` → `baselines.py` imported `xgboost` at module level. xgboost is not in `requirements-api.txt`, so the API container would have **crashed on startup** with `ModuleNotFoundError`.

**Fix:** the import is now lazy, inside `create_xgboost()`, with a `TYPE_CHECKING` guard. Verified with `import src.api.app` in the lean venv, and the full suite still passes (211 tests).

### What the new tests establish

| File | Properties verified |
|---|---|
| `tests/test_performance.py` | Metrics match hand-computed values (Sharpe, Sortino, drawdown incl. initial equity, CAGR, VaR/CVaR, profit factor). Undefined metrics return `None` plus a reason. Regression tests for the legacy drawdown/Sortino bugs |
| `tests/test_portfolio_backtest.py` | Exact P&L of a long target trade. Gap-through stop fills at the open. Stop-first on ambiguous bars. Short horizon exit. No overlapping positions; equity = cash + MTM identity. **No look-ahead** (perturbing future bars leaves past equity unchanged). Costs reduce P&L monotonically. Integer sizing with floor and clamp. Date-window handling |
| `tests/test_walk_forward.py` | Every training event resolves before its refit index (purge). Scores are invariant to future data. A disabled filter approves everything. Diagnostics are well-formed |
| `tests/test_api.py` | Health and dataset endpoints. The quality report flags the synthetic dataset as `fail`. Run → persist → rerun gives an identical result. Pydantic 422s. A too-short dataset fails and is recorded. Bearer token enforced. CSV export, compare, delete. JSON safe (no NaN/Inf) |

## 2. API smoke test (TestClient, synthetic dataset)

- A full run with the ML filter takes ~2.8 s. Re-running reproduces the identical Sharpe (0.5608).
- The 12-row FirstRate sample is rejected with 422 "Need at least 23 bars".
- The experiment record stores dataset SHA-256, provenance, git commit (`7dd2735…+dirty`), library versions and seed.

These numbers are on **synthetic** data. They show the engine works; they are not evidence of a trading edge.

## 3. Browser verification (preview servers: API :8000, web :3000)

| Check | Result |
|---|---|
| `/lab` loads with the synthetic-data provenance badge | ✅ |
| Run with ML filter | ✅ +200.54 %, Sharpe 0.56, MaxDD 10.10 %, 113 trades, OOS AUC 0.637 |
| Run without filter | ✅ +166.39 %, Sharpe 0.44, MaxDD 17.35 %, 201 trades |
| Compare two runs | ✅ Equity overlay, metrics table, config diff (`meta_filter.enabled`) |
| Trades table sort, filter, CSV | ✅ |
| Data-quality panel shows the splice, constant-vol and low-vol flags | ✅ |
| Mobile (375 px) layout | ✅ Panels stack, no horizontal overflow |
| Narrative site `/` shows the provenance banner and corrected wording | ✅ |
| Console errors | None |
| API down → lab shows an offline screen with instructions | ✅ |

## 4. API container (`Dockerfile.api`)

Docker Engine 29.10.1 (Docker Desktop). Ran `docker build -f Dockerfile.api -t es-research-api:verify .` and `docker run -p 8001:8000 -e RESEARCH_API_TOKEN=…`.

| Check | Result |
|---|---|
| Image builds from `requirements-api.txt` (no xgboost/Jupyter) | ✅ |
| Container `HEALTHCHECK` | ✅ `healthy` |
| Runs as non-root | ✅ user `research` |
| `/api/health`, `/api/datasets` | ✅ 200. Datasets: `es-daily-synthetic` (synthetic, quality `fail`), `es-daily-qc-2024q1` (real, `pass`). The FirstRate sample is absent by design: `data/raw/` is not baked into the image |
| `POST /api/experiments` without a token | ✅ 401 |
| Default run (ML filter off) | ✅ Total return +166.39 %, Sharpe 0.4367, MaxDD 17.35 %, 201 trades. Identical to the native run in §3 |
| `rerun` | ✅ Identical metrics |
| `trades.csv` export | ✅ |
| Known gap | `git_commit` is recorded as `null` in the container because `.git` is not in the image. Pass the commit as a build arg or env var if container-run provenance is needed |

## 5. Not verified

| Item | Reason |
|---|---|
| GitHub Actions CI (`.github/workflows/ci.yml`) | Requires a push, which was not done without approval |
| Any result on real full-history ES data | No licensed dataset available (see DATA_QUALITY_AUDIT.md) |
| Production deployment | Not performed (see DEPLOYMENT.md) |
| Load or concurrency testing | Out of scope for a single-researcher service. A simple 30 req/min rate limit is in place |
