# DATABASE_AUDIT.md

## 1. Current state (before this pass)

There is **no database.** Persistence is:

- Parquet files in `data/processed/` with YAML sidecars (checksum, period, status).
- JSON outputs in `experiments/stageN/*.json`, written once per script run.
- JSON copies in `artifacts/` and `app/api/data/`, served statically by Next.js route handlers.

Strengths: immutable, diff-able, hash-verified holdout access record.

Gaps:

- There is no experiment registry: you cannot list runs, find which dataset hash or config produced a number, or re-run a result.
- The code version (git SHA) and library versions are not recorded per run.
- There are no user-created experiments, saved configurations or comparisons.
- There is no relational link between datasets → experiments → results.

## 2. Workload analysis

- **Market data:** ~4.4k daily rows per instrument. Intraday 1-min ES for 15 years is ~5.5M rows. Parquet plus pandas or DuckDB handles both comfortably on a laptop. **A time-series database is not justified.**
- **Research metadata:** small and relational (datasets, experiments, results, tags). Writes are rare and single-user today.

## 3. Decision

**SQLite** (stdlib `sqlite3`) for research metadata, with versioned SQL migrations (`src/store/migrations/*.sql`) applied on start-up. Parquet stays the storage for market data. The schema is plain ANSI SQL so it can be pointed at PostgreSQL later (see ARCHITECTURE_DECISIONS.md, ADR-004).

### Schema (implemented, `src/store/migrations/001_initial.sql`)

| Table | Purpose | Key constraints |
|---|---|---|
| `schema_migrations` | applied migration versions | PK version |
| `datasets` | registered datasets plus provenance | PK id (slug). UNIQUE(sha256). CHECK provenance IN ('real','synthetic','derived') |
| `experiments` | one row per research run: config, dataset hash, code version, library versions, seed, status, timings | FK dataset_id → datasets. CHECK status. INDEX(created_at), INDEX(dataset_id) |
| `experiment_results` | metrics JSON, equity curve, trades, diagnostics (1:1 with experiments) | PK/FK experiment_id ON DELETE CASCADE |

Transactions: an experiment row is created as `running`. The result row and status update are then written in a single transaction, and failures are recorded with the error message. Foreign keys are enforced (`PRAGMA foreign_keys=ON`). WAL mode allows concurrent reads.

### Reproducibility record per experiment

`dataset_id`, `dataset_sha256`, the full normalised `config_json`, `engine_version`, `git_commit`, `library_versions` (numpy, pandas, scikit-learn, python), `random_seed`, `created_at`, `duration_ms`. A re-run endpoint re-executes the stored config and refuses if the dataset hash has changed.

## 4. Not implemented (documented)

Multi-user tables (users, ownership, ACLs) are not implemented, because the product is a single-researcher tool today (see RISK_REGISTER R-07). The `experiments` table has an `owner` column reserved for that future work.
