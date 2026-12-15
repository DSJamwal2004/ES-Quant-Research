# ARCHITECTURE_DECISIONS.md

Lightweight ADRs. Each records context, the decision taken, and its consequences.

## ADR-001: Treat data provenance as a first-class, enforced field

**Context:** The audit found synthetic data presented as vendor data (C-1).

**Decision:**
- Every dataset row carries `provenance ∈ {real, synthetic, derived}`, provider, licence note, adjustment and SHA-256.
- Every experiment copies the dataset hash and provenance at run time.
- The UI shows provenance on every result, banner, history row and comparison, and warns when you compare across provenances.
- Synthetic files keep their names so historical experiments stay reproducible, but their sidecars are corrected.

**Consequences:** It is impossible to view a result without its data lineage. Corrections are additive (no history rewriting).

## ADR-002: One Python research engine; the frontend never recomputes metrics

**Context:** Duplicating quant logic in TypeScript would create two sources of truth.

**Decision:**
- All calculations stay in `src/`.
- Next.js only presents API output.
- The narrative's static artifacts remain but are stamped with provenance.

**Consequences:** The lab needs the Python service running. The narrative still works statically (for example on Vercel).

## ADR-003: FastAPI service behind a Next.js server-side proxy

**Context:** The browser needs compute. Secrets must not reach the client. CORS adds friction.

**Decision:**
- Add a FastAPI app (`src/api/app.py`) with pydantic bounds on every parameter.
- Next.js `app/engine/[...path]/route.ts` forwards same-origin requests. It adds `RESEARCH_API_TOKEN` server-side, rejects path traversal, and supports `RESEARCH_LAB_READONLY`.

**Alternatives rejected:**
- Next.js route handlers spawning Python: fragile, slow cold start.
- Rewriting the engine in TypeScript: duplicated logic (ADR-002).

## ADR-004: SQLite with SQL migrations for research metadata; Parquet for market data

**Context:** The workload is single-researcher, small relational metadata (see DATABASE_AUDIT.md).

**Decision:**
- stdlib `sqlite3`, WAL mode, foreign keys on, ordered `.sql` migrations tracked in `schema_migrations`.
- Plain ANSI SQL, so moving to Postgres is a connection swap plus `ON CONFLICT` (already Postgres-compatible).
- No time-series database: 4.4k daily rows, or even 5M 1-minute rows, fit Parquet + pandas.

**Consequences:** Hosting needs a persistent volume (DEPLOYMENT.md). Multi-writer scaling is deferred.

## ADR-005: Synchronous in-request computation, with caps

**Context:** A daily backtest takes ~0.1 s. The walk-forward ML filter takes ~2.5 s (≈18 refits).

**Decision:**
- Run synchronously.
- Pydantic caps bound the cost: `retrain_every ≥ 21`, `n_estimators ≤ 500`, `max_depth ≤ 12`.
- A per-client rate limit (30 runs/min) applies.

**Revisit when:** intraday data, parameter sweeps or many users arrive. Then move to a job table (`experiments.status='running'` already exists) plus a worker process, with progress polling.

## ADR-006: Daily mark-to-market, single-position portfolio engine replaces trade-list compounding

**Context:** Defects H-1..H-6.

**Decision:** Add `src/backtesting/portfolio.py`:
- one position at a time,
- explicit fills (Open[t+1] entry, gap-aware exits, adverse slippage per fill),
- integer-contract sizing from information at Close[t],
- daily equity in USD.

All statistics come from `src/evaluation/performance.py`, and undefined values are `None` with a reason. The legacy modules remain, with bug fixes, only to reproduce the historical stage scripts.

## ADR-007: Walk-forward meta-filter with purge-by-construction

**Context:** The original protocol used static partitions and reused Dev for selection (C-3).

**Decision:**
- Expanding-window refits every N sessions.
- The training set for a refit at bar r contains only events with `event_end_index < r`.
- Predictions are batched per refit segment.
- Report OOS AUC, Brier skill and calibration *separately* from portfolio P&L.

**Consequences:**
- No look-ahead is verified by a future-perturbation test.
- The ML filter is presented as a ranking tool whose economic value must be shown by an A/B comparison (filter on vs off). It is never shown by classification metrics alone.

## ADR-008: No LLM assistant in this pass

**Context:** The brief invites an AI research assistant, but an LLM adds cost, needs an API key, and adds no correctness.

**Decision:** Defer. When added, it must:
- be a provider-abstracted service in `src/assistant/`,
- receive only stored experiment JSON (metrics, config, provenance) as context,
- emit structured output that cites experiment IDs,
- refuse to state numbers not present in its context.

**Consequences:** "AI" in the product today means the walk-forward meta-labeling model, which is labelled as such.
