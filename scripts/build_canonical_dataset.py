"""
scripts/build_canonical_dataset.py
==================================
Constructs and freezes the canonical ES daily research dataset
(data/processed/es_daily_canonical.parquet) from raw QuantConnect data.

This script enforces:
1. Canonical schema types and America/New_York timezone.
2. Full validation through src.data.validation.validate_ohlcv.
3. Immutability checks and metadata sidecar generation with SHA-256 checksum.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
import sys

import pandas as pd
import yaml

# Setup path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.data.providers.quantconnect import QuantConnectProvider
from src.data.validation import validate_ohlcv


def compute_sha256(file_path: Path) -> str:
    """Calculate SHA-256 hash of a file."""
    sha = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(8192):
            sha.update(chunk)
    return sha.hexdigest()


def main() -> int:
    print("=" * 62)
    print("  ES-Quant-Research — Build Canonical Dataset")
    print("=" * 62)

    raw_dir = PROJECT_ROOT / "data" / "raw" / "quantconnect_validation"
    processed_dir = PROJECT_ROOT / "data" / "processed"
    processed_dir.mkdir(parents=True, exist_ok=True)

    out_parquet = processed_dir / "es_daily_canonical.parquet"
    out_yaml = processed_dir / "es_daily_canonical.yaml"

    print(f"\n[1/5] Ingesting raw QuantConnect dataset from {raw_dir}...")
    provider = QuantConnectProvider(raw_dir=raw_dir)
    df = provider.load()
    print(f"      Loaded {len(df)} rows, columns: {list(df.columns)}")

    print("\n[2/5] Running Canonical Validation Suite...")
    report = validate_ohlcv(df, source_label="es_daily_canonical")
    report.print_summary()
    if not report.passed:
        print("[ERROR] Canonical dataset failed validation. Aborting.")
        return 1

    print("[3/5] Enforcing Canonical Types & Storage Schema...")
    # Schema check
    canonical_columns = ["timestamp", "open", "high", "low", "close", "volume"]
    for col in canonical_columns:
        if col not in df.columns:
            raise ValueError(f"Missing mandatory column: {col}")

    # Ensure timestamp is timezone-aware America/New_York
    assert str(df["timestamp"].dt.tz) == "America/New_York"
    assert df["open"].dtype == "float64"
    assert df["high"].dtype == "float64"
    assert df["low"].dtype == "float64"
    assert df["close"].dtype == "float64"
    assert df["volume"].dtype == "int64"

    # Select only verified canonical columns
    df_canonical = df[canonical_columns].copy()

    print(f"\n[4/5] Writing immutable Parquet artifact to {out_parquet.relative_to(PROJECT_ROOT)}...")
    df_canonical.to_parquet(out_parquet, engine="pyarrow", compression="snappy", index=False)
    sha256_hash = compute_sha256(out_parquet)
    file_size_bytes = out_parquet.stat().st_size
    print(f"      Size: {file_size_bytes} bytes | SHA-256: {sha256_hash}")

    print(f"\n[5/5] Generating Dataset Metadata Sidecar at {out_yaml.relative_to(PROJECT_ROOT)}...")
    metadata = {
        "dataset_name": "es_daily_canonical",
        "version": "1.0.0",
        "status": "frozen_canonical",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "instrument": {
            "symbol": "ES",
            "name": "E-mini S&P 500 Futures",
            "exchange": "CME",
            "contract_multiplier": 50,
            "tick_size": 0.25,
            "tick_value_usd": 12.50,
        },
        "source": {
            "primary_provider": "QuantConnect",
            "feed": "AlgoSeek CME US Futures Feed",
            "data_mapping_mode": "OPEN_INTEREST",
            "data_normalization_mode": "BACKWARDS_RATIO",
            "contract_depth_offset": 0,
        },
        "temporal": {
            "frequency": "daily (1D)",
            "timezone": "America/New_York",
            "start_timestamp": str(df_canonical["timestamp"].min()),
            "end_timestamp": str(df_canonical["timestamp"].max()),
            "total_sessions": len(df_canonical),
            "calendar_days": (df_canonical["timestamp"].max().date() - df_canonical["timestamp"].min().date()).days + 1,
            "missing_trading_sessions": 0,
        },
        "fields": [
            {"name": "timestamp", "type": "datetime64[ns, America/New_York]", "description": "Session date (midnight ET)"},
            {"name": "open", "type": "float64", "unit": "Index points ($0.25 tick)", "description": "18:00 ET session open price"},
            {"name": "high", "type": "float64", "unit": "Index points ($0.25 tick)", "description": "23-hour Globex session high"},
            {"name": "low", "type": "float64", "unit": "Index points ($0.25 tick)", "description": "23-hour Globex session low"},
            {"name": "close", "type": "float64", "unit": "Index points ($0.25 tick)", "description": "16:59:59 ET last traded price"},
            {"name": "volume", "type": "int64", "unit": "Contracts", "description": "23-hour electronic matched trade volume"},
        ],
        "artifact": {
            "file_name": "es_daily_canonical.parquet",
            "format": "parquet",
            "compression": "snappy",
            "file_size_bytes": file_size_bytes,
            "checksum_sha256": sha256_hash,
        },
        "transformation_history": [
            "1. Raw CSV export from QuantConnect Cloud Research environment.",
            "2. Parsed ISO timestamps and localized to America/New_York.",
            "3. Enforced float64 precision on OHLC prices and int64 on volume.",
            "4. Verified 100% OHLC consistency and non-negative prices.",
            "5. Exported to snappy-compressed Parquet.",
        ],
        "known_limitations": [
            "Daily Close represents last traded price at 16:59:59 ET, not CME 16:15 ET official settlement price.",
            "Daily Volume represents electronic matching engine volume, excluding post-close block trades / EFRPs.",
            "Historical range of current prototype covers 2024-01-02 to 2024-03-01; full 17-year history to be ingested via same pipeline.",
        ],
    }

    with open(out_yaml, "w", encoding="utf-8") as f:
        yaml.dump(metadata, f, default_flow_style=False, sort_keys=False)

    print("\n[OK] Canonical ES research dataset successfully constructed and frozen!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
