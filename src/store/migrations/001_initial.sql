-- 001_initial.sql : research metadata schema (ANSI SQL; SQLite-first, Postgres-portable)

CREATE TABLE IF NOT EXISTS datasets (
    id                TEXT PRIMARY KEY,                 -- slug, e.g. es-daily-synthetic
    name              TEXT NOT NULL,
    instrument        TEXT NOT NULL,
    frequency         TEXT NOT NULL,                    -- '1d'
    provenance        TEXT NOT NULL CHECK (provenance IN ('real', 'synthetic', 'derived')),
    provider          TEXT NOT NULL,
    license_note      TEXT,
    adjustment        TEXT NOT NULL,                    -- ratio | absolute | unadjusted | n/a
    timezone          TEXT NOT NULL,
    path              TEXT NOT NULL,                    -- path relative to project root
    sha256            TEXT NOT NULL UNIQUE,
    n_rows            INTEGER NOT NULL CHECK (n_rows >= 0),
    start_date        TEXT,
    end_date          TEXT,
    quality_status    TEXT NOT NULL CHECK (quality_status IN ('pass', 'warn', 'fail', 'unknown')),
    quality_json      TEXT,
    description       TEXT,
    registered_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS experiments (
    id                TEXT PRIMARY KEY,                 -- uuid4 hex
    name              TEXT NOT NULL,
    notes             TEXT,
    owner             TEXT,                             -- reserved for multi-user
    dataset_id        TEXT NOT NULL REFERENCES datasets(id),
    dataset_sha256    TEXT NOT NULL,
    dataset_provenance TEXT NOT NULL,
    config_json       TEXT NOT NULL,
    engine_version    TEXT NOT NULL,
    git_commit        TEXT,
    library_versions  TEXT NOT NULL,
    random_seed       INTEGER,
    status            TEXT NOT NULL CHECK (status IN ('running', 'completed', 'failed')),
    error             TEXT,
    parent_id         TEXT REFERENCES experiments(id),  -- set when created by re-run
    created_at        TEXT NOT NULL,
    duration_ms       INTEGER
);
CREATE INDEX IF NOT EXISTS ix_experiments_created ON experiments(created_at);
CREATE INDEX IF NOT EXISTS ix_experiments_dataset ON experiments(dataset_id);

CREATE TABLE IF NOT EXISTS experiment_results (
    experiment_id     TEXT PRIMARY KEY REFERENCES experiments(id) ON DELETE CASCADE,
    metrics_json      TEXT NOT NULL,
    equity_json       TEXT NOT NULL,
    trades_json       TEXT NOT NULL,
    diagnostics_json  TEXT NOT NULL,
    ml_json           TEXT
);
