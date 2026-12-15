"""
src.research.runner
===================
Reproducible experiment orchestration: load a registered dataset, run the portfolio
backtest (optionally with the walk-forward meta-filter), and persist config, provenance,
reproducibility metadata and results in one transaction.
"""

from __future__ import annotations

import json
import platform
import sqlite3
import subprocess
import time
import uuid
from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
import sklearn

from src.backtesting.portfolio import (
    BacktestConfig, CostModel, SizingConfig, StrategyConfig, run_backtest,
)
from src.data.config_loader import PROJECT_ROOT
from src.data.registry import dataset_path, get_dataset, load_canonical, sha256_file
from src.evaluation.performance import clean_for_json
from src.models.walk_forward import MetaFilterConfig, WalkForwardMetaFilter

ENGINE_VERSION = "portfolio-1.0.0"


class ExperimentError(RuntimeError):
    pass


def _git_commit() -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=PROJECT_ROOT, capture_output=True,
                             text=True, timeout=5)
        sha = out.stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "src"], cwd=PROJECT_ROOT,
                               capture_output=True, text=True, timeout=5).stdout.strip()
        return (sha + ("+dirty" if dirty else "")) if sha else None
    except Exception:  # pragma: no cover - git not available in some deployments
        return None


def library_versions() -> dict[str, str]:
    return {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
            "scikit-learn": sklearn.__version__, "engine": ENGINE_VERSION}


def build_configs(cfg: dict[str, Any]) -> tuple[BacktestConfig, MetaFilterConfig]:
    """Convert a normalised experiment config dict into engine dataclasses."""
    bt = BacktestConfig(
        strategy=StrategyConfig(**cfg.get("strategy", {})),
        sizing=SizingConfig(**cfg.get("sizing", {})),
        costs=CostModel(**cfg.get("costs", {})),
        initial_capital=float(cfg.get("initial_capital", 100_000.0)),
        risk_free_annual=float(cfg.get("risk_free_annual", 0.0)),
        start=cfg.get("start"), end=cfg.get("end"),
    )
    mf = MetaFilterConfig(**cfg.get("meta_filter", {}))
    return bt, mf


def normalise_config(cfg: dict[str, Any]) -> dict[str, Any]:
    """Fill defaults so the stored config is complete and re-runnable."""
    bt, mf = build_configs(cfg)
    d = bt.to_dict()
    d["meta_filter"] = mf.to_dict()
    return d


def _downsample_idx(n: int, max_points: int) -> np.ndarray:
    if n <= max_points:
        return np.arange(n)
    idx = np.unique(np.linspace(0, n - 1, max_points).round().astype(int))
    return idx


def execute(df: pd.DataFrame, cfg: dict[str, Any]) -> dict[str, Any]:
    """Run an experiment in memory and return a JSON-safe result payload (no persistence)."""
    bt, mf = build_configs(cfg)
    flt = WalkForwardMetaFilter(df, bt.strategy, mf) if mf.enabled else None
    res = run_backtest(df, bt, approve=flt.approve if flt else None)
    eq = res.equity_frame()
    ml = None
    if flt:
        i0 = res.diagnostics["warmup_bars_before_start"]
        ml = flt.diagnostics(start_idx=i0, end_idx=i0 + len(res.dates) - 1)
    return clean_for_json({
        "metrics": res.metrics.to_dict(),
        "equity": eq.to_dict(orient="list"),
        "trades": [asdict(t) for t in res.trades],
        "diagnostics": res.diagnostics,
        "ml": ml,
    })


def run_experiment(conn: sqlite3.Connection, dataset_id: str, config: dict[str, Any], *, name: str,
                   notes: str | None = None, parent_id: str | None = None,
                   expected_sha256: str | None = None) -> dict[str, Any]:
    ds = get_dataset(conn, dataset_id)
    if ds is None:
        raise ExperimentError(f"Unknown dataset '{dataset_id}'.")
    path = dataset_path(ds)
    digest = sha256_file(path)
    if digest != ds["sha256"]:
        raise ExperimentError(f"Dataset file hash changed since registration ({dataset_id}); re-register it.")
    if expected_sha256 and expected_sha256 != digest:
        raise ExperimentError("Dataset content differs from the original run; exact reproduction is impossible.")

    cfg = normalise_config(config)
    exp_id = uuid.uuid4().hex
    now = datetime.now(timezone.utc).isoformat()
    with conn:
        conn.execute(
            "INSERT INTO experiments (id, name, notes, dataset_id, dataset_sha256, dataset_provenance, config_json, "
            "engine_version, git_commit, library_versions, random_seed, status, parent_id, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?, 'running', ?, ?)",
            (exp_id, name, notes, dataset_id, digest, ds["provenance"], json.dumps(cfg), ENGINE_VERSION,
             _git_commit(), json.dumps(library_versions()), cfg["meta_filter"]["random_state"], parent_id, now))
    t0 = time.perf_counter()
    try:
        df = load_canonical(path)
        payload = execute(df, cfg)
    except Exception as e:  # record failure, then re-raise as a domain error
        with conn:
            conn.execute("UPDATE experiments SET status='failed', error=?, duration_ms=? WHERE id=?",
                         (f"{type(e).__name__}: {e}", int((time.perf_counter() - t0) * 1000), exp_id))
        raise ExperimentError(str(e)) from e
    ms = int((time.perf_counter() - t0) * 1000)
    with conn:
        conn.execute("INSERT INTO experiment_results (experiment_id, metrics_json, equity_json, trades_json, "
                     "diagnostics_json, ml_json) VALUES (?,?,?,?,?,?)",
                     (exp_id, json.dumps(payload["metrics"]), json.dumps(payload["equity"]),
                      json.dumps(payload["trades"]), json.dumps(payload["diagnostics"]),
                      json.dumps(payload["ml"]) if payload["ml"] is not None else None))
        conn.execute("UPDATE experiments SET status='completed', duration_ms=? WHERE id=?", (ms, exp_id))
    return get_experiment(conn, exp_id)


def _exp_row(r: sqlite3.Row) -> dict[str, Any]:
    d = dict(r)
    d["config"] = json.loads(d.pop("config_json"))
    d["library_versions"] = json.loads(d["library_versions"])
    return d


def list_experiments(conn: sqlite3.Connection, limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT e.*, r.metrics_json FROM experiments e LEFT JOIN experiment_results r ON r.experiment_id = e.id "
        "ORDER BY e.created_at DESC LIMIT ? OFFSET ?", (limit, offset)).fetchall()
    out = []
    for r in rows:
        d = _exp_row(r)
        m = json.loads(d.pop("metrics_json")) if d.get("metrics_json") else None
        keys = ("total_return", "cagr", "sharpe", "max_drawdown", "n_trades", "win_rate")
        d["headline"] = {k: m["values"].get(k) for k in keys} if m else None
        out.append(d)
    return out


def get_experiment(conn: sqlite3.Connection, exp_id: str, include_series: bool = True,
                   max_points: int = 6000) -> dict[str, Any] | None:
    r = conn.execute("SELECT * FROM experiments WHERE id = ?", (exp_id,)).fetchone()
    if r is None:
        return None
    d = _exp_row(r)
    res = conn.execute("SELECT * FROM experiment_results WHERE experiment_id = ?", (exp_id,)).fetchone()
    if res is not None:
        d["metrics"] = json.loads(res["metrics_json"])
        d["diagnostics"] = json.loads(res["diagnostics_json"])
        d["ml"] = json.loads(res["ml_json"]) if res["ml_json"] else None
        d["trades"] = json.loads(res["trades_json"])
        if include_series:
            eq = json.loads(res["equity_json"])
            idx = _downsample_idx(len(eq["date"]), max_points)
            d["equity"] = {k: [v[i] for i in idx] for k, v in eq.items()}
            d["equity_downsampled"] = bool(len(idx) < len(eq["date"]))
    return d


def rerun_experiment(conn: sqlite3.Connection, exp_id: str) -> dict[str, Any]:
    orig = get_experiment(conn, exp_id, include_series=False)
    if orig is None:
        raise ExperimentError(f"Unknown experiment '{exp_id}'.")
    return run_experiment(conn, orig["dataset_id"], orig["config"], name=f"{orig['name']} (re-run)",
                          notes=f"Re-run of {exp_id}", parent_id=exp_id, expected_sha256=orig["dataset_sha256"])


def full_equity(conn: sqlite3.Connection, exp_id: str) -> dict[str, list] | None:
    res = conn.execute("SELECT equity_json FROM experiment_results WHERE experiment_id = ?", (exp_id,)).fetchone()
    return json.loads(res["equity_json"]) if res else None


def delete_experiment(conn: sqlite3.Connection, exp_id: str) -> bool:
    with conn:
        conn.execute("UPDATE experiments SET parent_id = NULL WHERE parent_id = ?", (exp_id,))
        cur = conn.execute("DELETE FROM experiments WHERE id = ?", (exp_id,))
    return cur.rowcount > 0
