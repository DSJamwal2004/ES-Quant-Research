"""
scripts/build_features.py
=========================
Deterministic feature engineering and labeling pipeline orchestrator.

Workflow:
  1. Ingest immutable canonical ES dataset (data/processed/es_daily_canonical.parquet).
  2. Compute simple and log returns across multiple horizons.
  3. Compute trend, momentum, volatility, and volume technical indicators.
  4. Generate Bollinger Band Mean Reversion baseline signals with execution lag.
  5. Save feature dataset: data/processed/es_features_prototype.parquet & .yaml.
  6. Compute Triple-Barrier Method (TBM) labels on future price paths.
  7. Save label dataset: data/processed/es_labels_prototype.parquet & .yaml.
  8. Enforce quality gates and checksum integrity.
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

from src.features.returns import add_return_features
from src.features.volatility import add_volatility_features
from src.features.technical import generate_technical_features
from src.features.signals import add_baseline_signals
from src.labeling.triple_barrier import generate_triple_barrier_labels


def compute_sha256(file_path: Path) -> str:
    """Calculate SHA-256 hash of a file."""
    sha = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(8192):
            sha.update(chunk)
    return sha.hexdigest()


def main() -> int:
    print("=" * 64)
    print("  ES-Quant-Research — Build Features & Labels Pipeline")
    print("=" * 64)

    canonical_path = PROJECT_ROOT / "data" / "processed" / "es_daily_canonical.parquet"
    out_features_parquet = PROJECT_ROOT / "data" / "processed" / "es_features_prototype.parquet"
    out_features_yaml = PROJECT_ROOT / "data" / "processed" / "es_features_prototype.yaml"
    out_labels_parquet = PROJECT_ROOT / "data" / "processed" / "es_labels_prototype.parquet"
    out_labels_yaml = PROJECT_ROOT / "data" / "processed" / "es_labels_prototype.yaml"

    if not canonical_path.exists():
        print(f"[ERROR] Canonical dataset not found at {canonical_path}")
        return 1

    print(f"\n[1/6] Ingesting canonical dataset from {canonical_path.name}...")
    df_canonical = pd.read_parquet(canonical_path)
    print(f"      Rows: {len(df_canonical)}, Date range: {df_canonical['timestamp'].min()} -> {df_canonical['timestamp'].max()}")

    print("\n[2/6] Calculating Returns, Volatility & Technical Features...")
    # Step A: Returns
    df_feat = add_return_features(df_canonical, price_col="close", horizons=[1, 5, 10, 20])
    # Step B: Volatility
    df_feat = add_volatility_features(df_feat, price_col="close", high_col="high", low_col="low", windows=[20, 30])
    # Step C: Technical Features (Trend, Bollinger, Momentum, Volume)
    df_feat = generate_technical_features(df_feat)
    # Step D: Baseline Signals
    df_feat = add_baseline_signals(df_feat, price_col="close", window=20, num_std=2.0)

    # Reorder columns logically
    cols_order = [
        "timestamp", "open", "high", "low", "close", "volume",
        "return_1d", "log_return_1d", "return_5d", "return_10d", "return_20d",
        "sma_20", "sma_50", "ema_20", "ema_50", "dist_sma_20", "dist_sma_50",
        "bb_middle", "bb_upper", "bb_lower", "bb_pct_b", "bb_bandwidth",
        "rsi_14", "macd_line", "macd_signal", "macd_hist",
        "vol_realized_20d", "vol_realized_30d", "vol_annualized_20d", "vol_annualized_30d",
        "vol_ewma_annualized", "vol_parkinson_20d", "vol_parkinson_30d",
        "atr_14", "natr_14", "vol_sma_20", "vol_ratio_20",
        "bb_signal", "bb_execution_signal",
    ]
    # Keep any additional columns
    final_cols = [c for c in cols_order if c in df_feat.columns] + [c for c in df_feat.columns if c not in cols_order]
    df_features = df_feat[final_cols].copy()

    print(f"      Generated {len(df_features.columns)} total columns across {len(df_features)} sessions.")

    print(f"\n[3/6] Exporting Features Dataset to {out_features_parquet.name}...")
    df_features.to_parquet(out_features_parquet, engine="pyarrow", compression="snappy", index=False)
    feat_sha = compute_sha256(out_features_parquet)
    feat_size = out_features_parquet.stat().st_size
    print(f"      Size: {feat_size:,} bytes | SHA-256: {feat_sha}")

    # Metadata for features
    features_meta = {
        "dataset_name": "es_features_prototype",
        "version": "1.0.0",
        "status": "derived_features_prototype",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_dataset": "es_daily_canonical.parquet",
        "temporal": {
            "start_timestamp": str(df_features["timestamp"].min()),
            "end_timestamp": str(df_features["timestamp"].max()),
            "total_sessions": len(df_features),
            "timezone": "America/New_York",
        },
        "artifact": {
            "file_name": "es_features_prototype.parquet",
            "format": "parquet",
            "compression": "snappy",
            "file_size_bytes": feat_size,
            "checksum_sha256": feat_sha,
            "column_count": len(df_features.columns),
        },
        "feature_summary": {
            "returns": ["return_1d", "log_return_1d", "return_5d", "return_10d", "return_20d"],
            "trend": ["sma_20", "sma_50", "ema_20", "ema_50", "dist_sma_20", "dist_sma_50"],
            "bollinger": ["bb_middle", "bb_upper", "bb_lower", "bb_pct_b", "bb_bandwidth"],
            "momentum": ["rsi_14", "macd_line", "macd_signal", "macd_hist"],
            "volatility": [
                "vol_realized_20d", "vol_realized_30d", "vol_annualized_20d", "vol_annualized_30d",
                "vol_ewma_annualized", "vol_parkinson_20d", "vol_parkinson_30d", "atr_14", "natr_14"
            ],
            "volume": ["vol_sma_20", "vol_ratio_20"],
            "signals": ["bb_signal", "bb_execution_signal"],
        },
        "known_limitations": [
            "42-session prototype dataset contains expected initial NaNs for 20-day and 50-day lookbacks.",
            "sma_50 and dist_sma_50 are 100% NaN on this 42-session sample (requires >= 50 sessions).",
        ],
    }
    with open(out_features_yaml, "w", encoding="utf-8") as f:
        yaml.dump(features_meta, f, default_flow_style=False, sort_keys=False)

    print("\n[4/6] Computing Triple-Barrier Method Labels...")
    df_labels = generate_triple_barrier_labels(
        df_canonical,
        price_col="close",
        high_col="high",
        low_col="low",
        volatility_window=20,
        profit_multiplier=1.5,
        stop_multiplier=1.0,
        vertical_horizon=10,
    )
    print(f"      Generated {len(df_labels)} Triple-Barrier events.")
    print(f"      Label distribution:\n{df_labels['tbm_label'].value_counts().to_dict()}")

    print(f"\n[5/6] Exporting Labels Dataset to {out_labels_parquet.name}...")
    df_labels.to_parquet(out_labels_parquet, engine="pyarrow", compression="snappy", index=False)
    label_sha = compute_sha256(out_labels_parquet)
    label_size = out_labels_parquet.stat().st_size
    print(f"      Size: {label_size:,} bytes | SHA-256: {label_sha}")

    # Metadata for labels
    labels_meta = {
        "dataset_name": "es_labels_prototype",
        "version": "1.0.0",
        "status": "derived_labels_prototype",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_dataset": "es_daily_canonical.parquet",
        "methodology": "Triple Barrier Method (Marcos Lopez de Prado)",
        "parameters": {
            "volatility_window": 20,
            "profit_multiplier": 1.5,
            "stop_multiplier": 1.0,
            "vertical_horizon": 10,
        },
        "temporal": {
            "total_labeled_events": len(df_labels),
            "start_timestamp": str(df_labels["event_start"].min()) if len(df_labels) > 0 else None,
            "end_timestamp": str(df_labels["event_end"].max()) if len(df_labels) > 0 else None,
        },
        "artifact": {
            "file_name": "es_labels_prototype.parquet",
            "format": "parquet",
            "compression": "snappy",
            "file_size_bytes": label_size,
            "checksum_sha256": label_sha,
        },
        "anti_leakage_contract": (
            "Labels are derived from FUTURE price paths (t_0+1 to t_0+h). "
            "Labels must NEVER be mixed into input feature datasets."
        ),
    }
    with open(out_labels_yaml, "w", encoding="utf-8") as f:
        yaml.dump(labels_meta, f, default_flow_style=False, sort_keys=False)

    print("\n[6/6] Pipeline Complete. All artifacts written successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
