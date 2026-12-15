"""
src.store.db
============
SQLite connection factory with versioned migrations (src/store/migrations/NNN_*.sql).

The database path comes from ``ES_RESEARCH_DB`` (default ``data/private/research.db``,
which is gitignored). Foreign keys are enforced and WAL journaling is enabled.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from src.data.config_loader import PROJECT_ROOT

MIGRATIONS_DIR = Path(__file__).parent / "migrations"


def default_db_path() -> Path:
    env = os.environ.get("ES_RESEARCH_DB")
    return Path(env) if env else PROJECT_ROOT / "data" / "private" / "research.db"


def _apply_migrations(conn: sqlite3.Connection) -> list[str]:
    conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
    done = {r[0] for r in conn.execute("SELECT version FROM schema_migrations")}
    applied = []
    for f in sorted(MIGRATIONS_DIR.glob("*.sql")):
        version = f.stem
        if version in done:
            continue
        with conn:
            conn.executescript(f.read_text(encoding="utf-8"))
            conn.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                         (version, datetime.now(timezone.utc).isoformat()))
        applied.append(version)
    return applied


def connect(path: str | Path | None = None) -> sqlite3.Connection:
    """Open (creating if needed) the research database and apply pending migrations."""
    p = Path(path) if path is not None else default_db_path()
    if str(p) != ":memory:":
        p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(p), check_same_thread=False, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    if str(p) != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL")
    conn.isolation_level = ""  # restore implicit transactions for `with conn:` blocks
    _apply_migrations(conn)
    return conn
