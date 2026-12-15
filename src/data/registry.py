"""
src.data.registry
=================
Dataset registry with provenance, plus an importer for licensed OHLCV exports.

Every dataset usable by the research engine is registered with:
  provenance (real | synthetic | derived), provider, licence note, price adjustment,
  timezone, SHA-256 of the canonical parquet, period, and a data-quality report.

Imported vendor data is written to ``data/private/datasets/`` (gitignored) so licensed
data is never committed. CLI:

    python -m src.data.registry import <file.csv> --id es-daily-firstrate \
        --name "ES continuous (FirstRate, ratio-adjusted)" --provider "FirstRate Data" \
        --adjustment ratio [--resample-daily] [--license-note "..."]

    python -m src.data.registry seed      # register bundled/local datasets
    python -m src.data.registry list
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sqlite3
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.data.config_loader import PROJECT_ROOT
from src.data.quality import assess_quality

log = logging.getLogger("es_research.registry")
PRIVATE_DIR = PROJECT_ROOT / "data" / "private" / "datasets"
CANONICAL_COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]


@dataclass(frozen=True)
class DatasetSpec:
    id: str
    name: str
    path: Path
    provenance: str
    provider: str
    adjustment: str
    instrument: str = "ES"
    frequency: str = "1d"
    timezone: str = "America/New_York"
    license_note: str | None = None
    description: str | None = None


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def load_canonical(path: Path) -> pd.DataFrame:
    df = pd.read_parquet(path)
    missing = [c for c in CANONICAL_COLUMNS[:5] if c not in df.columns]
    if missing:
        raise ValueError(f"{path} is missing canonical columns {missing}")
    if "volume" not in df.columns:
        df["volume"] = 0
    return df[CANONICAL_COLUMNS].sort_values("timestamp").reset_index(drop=True)


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()
    except ValueError:
        return str(path.resolve())


def register(conn: sqlite3.Connection, spec: DatasetSpec) -> dict[str, Any]:
    """Register (or refresh) a dataset. Re-registering with a different file hash updates the row."""
    df = load_canonical(spec.path)
    q = assess_quality(df)
    digest = sha256_file(spec.path)
    row = dict(id=spec.id, name=spec.name, instrument=spec.instrument, frequency=spec.frequency,
               provenance=spec.provenance, provider=spec.provider, license_note=spec.license_note,
               adjustment=spec.adjustment, timezone=spec.timezone, path=_rel(spec.path), sha256=digest,
               n_rows=len(df), start_date=q.start, end_date=q.end, quality_status=q.status,
               quality_json=json.dumps(q.to_dict()), description=spec.description,
               registered_at=datetime.now(timezone.utc).isoformat())
    cols = ", ".join(row)
    ph = ", ".join(f":{k}" for k in row)
    upd = ", ".join(f"{k}=excluded.{k}" for k in row if k != "id")
    with conn:
        conn.execute(f"INSERT INTO datasets ({cols}) VALUES ({ph}) ON CONFLICT(id) DO UPDATE SET {upd}", row)
    return row


def get_dataset(conn: sqlite3.Connection, dataset_id: str) -> dict[str, Any] | None:
    r = conn.execute("SELECT * FROM datasets WHERE id = ?", (dataset_id,)).fetchone()
    return dict(r) if r else None


def list_datasets(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [dict(r) for r in conn.execute(
        "SELECT id, name, instrument, frequency, provenance, provider, license_note, adjustment, timezone, "
        "sha256, n_rows, start_date, end_date, quality_status, description, registered_at "
        "FROM datasets ORDER BY provenance = 'synthetic', id")]


def dataset_path(row: dict[str, Any]) -> Path:
    p = Path(row["path"])
    return p if p.is_absolute() else PROJECT_ROOT / p


# ---------------------------------------------------------------------------
# Import of vendor exports
# ---------------------------------------------------------------------------

_TIME_COLS = ("timestamp", "time", "datetime", "date", "ts_event", "ts")


def normalise_ohlcv(raw: pd.DataFrame, tz: str = "America/New_York", price_scale: float | None = None) -> pd.DataFrame:
    """Map common vendor CSV layouts (FirstRate, QuantConnect, Databento, generic) to the canonical schema."""
    cols = {c.lower().strip(): c for c in raw.columns}
    tcol = next((cols[c] for c in _TIME_COLS if c in cols), None)
    if tcol is None:
        raise ValueError(f"No timestamp column found (looked for {_TIME_COLS}).")
    out = pd.DataFrame()
    t = raw[tcol]
    if pd.api.types.is_integer_dtype(t) and t.astype("int64").median() > 1e17:   # Databento ns epoch
        ts = pd.to_datetime(t, unit="ns", utc=True).dt.tz_convert(tz)
    else:
        ts = pd.to_datetime(t, utc=False)
        ts = ts.dt.tz_localize(tz) if ts.dt.tz is None else ts.dt.tz_convert(tz)
    out["timestamp"] = ts
    for k in ("open", "high", "low", "close"):
        if k not in cols:
            raise ValueError(f"Missing column '{k}'.")
        out[k] = pd.to_numeric(raw[cols[k]], errors="coerce").astype(float)
    out["volume"] = pd.to_numeric(raw[cols["volume"]], errors="coerce").fillna(0).astype("int64") if "volume" in cols else 0
    scale = price_scale
    if scale is None and out["close"].median() > 1e6:   # Databento fixed-point prices (1e-9)
        scale = 1e-9
    if scale:
        for k in ("open", "high", "low", "close"):
            out[k] = out[k] * scale
    return out.sort_values("timestamp").drop_duplicates("timestamp", keep="last").reset_index(drop=True)


def resample_to_cme_sessions(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate intraday bars into CME Globex daily sessions (18:00 ET prior day -> 17:00 ET).

    A bar starting at or after 18:00 ET belongs to the next calendar day's session; weekend
    sessions roll forward to Monday.
    """
    t = df["timestamp"]
    sess = (t + pd.Timedelta(hours=6)).dt.normalize()          # 18:00 -> next day 00:00
    wd = sess.dt.dayofweek
    sess = sess + pd.to_timedelta(np.where(wd == 5, 2, np.where(wd == 6, 1, 0)), unit="D")
    g = df.assign(session=sess).groupby("session", sort=True)
    out = pd.DataFrame({"open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(),
                        "close": g["close"].last(), "volume": g["volume"].sum()}).reset_index()
    return out.rename(columns={"session": "timestamp"})[CANONICAL_COLUMNS]


def import_csv(conn: sqlite3.Connection, csv_path: Path, *, dataset_id: str, name: str, provider: str,
               adjustment: str, provenance: str = "real", tz: str = "America/New_York",
               resample_daily: bool = False, license_note: str | None = None,
               description: str | None = None, price_scale: float | None = None) -> dict[str, Any]:
    raw = pd.read_csv(csv_path)
    df = normalise_ohlcv(raw, tz=tz, price_scale=price_scale)
    if resample_daily:
        df = resample_to_cme_sessions(df)
    PRIVATE_DIR.mkdir(parents=True, exist_ok=True)
    out = PRIVATE_DIR / f"{dataset_id}.parquet"
    df.to_parquet(out, index=False)
    meta = {"source_file": str(csv_path), "source_sha256": sha256_file(csv_path), "provider": provider,
            "provenance": provenance, "adjustment": adjustment, "resampled_to_cme_sessions": resample_daily,
            "imported_at": datetime.now(timezone.utc).isoformat(), "license_note": license_note}
    out.with_suffix(".provenance.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return register(conn, DatasetSpec(id=dataset_id, name=name, path=out, provenance=provenance,
                                      provider=provider, adjustment=adjustment, timezone=tz,
                                      license_note=license_note, description=description))


# ---------------------------------------------------------------------------
# Seed: datasets that ship with (or are already present in) this repository
# ---------------------------------------------------------------------------

def seed_default_datasets(conn: sqlite3.Connection) -> list[str]:
    registered: list[str] = []
    proc = PROJECT_ROOT / "data" / "processed"
    specs = [
        DatasetSpec(
            id="es-daily-synthetic", name="ES-like daily series (SYNTHETIC, 2009–2026)",
            path=proc / "es_daily_canonical_full.parquet", provenance="synthetic",
            provider="Generated by scripts/build_full_pipeline.py", adjustment="n/a",
            description="Seeded random walk through hand-picked anchor prices with 41 real sessions spliced in. "
                        "For exercising the engine only; results are NOT evidence about ES. See DATA_QUALITY_AUDIT.md."),
        DatasetSpec(
            id="es-daily-qc-2024q1", name="ES continuous daily, QuantConnect sample (Jan–Feb 2024)",
            path=proc / "es_daily_canonical.parquet", provenance="real",
            provider="QuantConnect (AlgoSeek CME)", adjustment="ratio",
            license_note="Vendor data under QuantConnect/AlgoSeek terms. Research use only; do not redistribute.",
            description="41 real sessions. Too short for meaningful backtests (20-day warm-up)."),
    ]
    fr = PROJECT_ROOT / "data" / "raw" / "firstrate" / "ES_1hour_sample.csv"
    for s in specs:
        if s.path.exists():
            try:
                register(conn, s)
                registered.append(s.id)
            except Exception as e:  # a broken local file must not block start-up
                log.warning("could not register %s: %s", s.id, e)
    if fr.exists() and get_dataset(conn, "es-daily-firstrate-sample") is None:
      try:
        import_csv(conn, fr, dataset_id="es-daily-firstrate-sample",
                   name="ES continuous, FirstRate free sample (Aug 2026, 1h→daily sessions)",
                   provider="FirstRate Data (free sample)", adjustment="unadjusted", resample_daily=True,
                   license_note="FirstRate sample licence; local use only.",
                   description="Real hourly sample aggregated to CME sessions. Too short to backtest.")
        registered.append("es-daily-firstrate-sample")
      except Exception as e:
        log.warning("could not import FirstRate sample: %s", e)
    return registered


def _main(argv: list[str] | None = None) -> int:
    from src.store.db import connect

    ap = argparse.ArgumentParser(prog="python -m src.data.registry")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("seed")
    sub.add_parser("list")
    imp = sub.add_parser("import")
    imp.add_argument("csv", type=Path)
    imp.add_argument("--id", required=True)
    imp.add_argument("--name", required=True)
    imp.add_argument("--provider", required=True)
    imp.add_argument("--adjustment", required=True, choices=["ratio", "absolute", "unadjusted"])
    imp.add_argument("--provenance", default="real", choices=["real", "synthetic", "derived"])
    imp.add_argument("--timezone", default="America/New_York")
    imp.add_argument("--resample-daily", action="store_true")
    imp.add_argument("--license-note")
    imp.add_argument("--description")
    imp.add_argument("--price-scale", type=float)
    a = ap.parse_args(argv)
    conn = connect()
    if a.cmd == "seed":
        print("registered:", seed_default_datasets(conn))
    elif a.cmd == "list":
        for d in list_datasets(conn):
            print(f"{d['id']:32} {d['provenance']:9} {d['n_rows']:6} {d['start_date']}..{d['end_date']} quality={d['quality_status']}")
    else:
        row = import_csv(conn, a.csv, dataset_id=a.id, name=a.name, provider=a.provider, adjustment=a.adjustment,
                         provenance=a.provenance, tz=a.timezone, resample_daily=a.resample_daily,
                         license_note=a.license_note, description=a.description, price_scale=a.price_scale)
        print(f"imported {row['id']}: {row['n_rows']} rows, quality={row['quality_status']}")
        if a.adjustment == "absolute":
            print("WARNING: absolute (difference) back-adjusted prices distort percentage returns.")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
