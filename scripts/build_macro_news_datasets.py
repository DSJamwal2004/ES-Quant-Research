"""
scripts/build_macro_news_datasets.py
====================================
Generates and freezes:
  1. data/processed/es_macro_features_full.parquet & .yaml (ALFRED Macro)
  2. data/processed/es_news_features_full.parquet & .yaml (FinBERT News Sentiment)
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
import sys

import pandas as pd
import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.features.macro import generate_macro_features
from src.features.news import generate_news_features


def compute_sha256(file_path: Path) -> str:
    """Calculate SHA-256 hash of a file."""
    sha = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(8192):
            sha.update(chunk)
    return sha.hexdigest()


def main() -> int:
    print("=" * 68)
    print("  ES-Quant-Research — Build Macro & News Features Datasets")
    print("=" * 68)

    canonical_path = PROJECT_ROOT / "data" / "processed" / "es_daily_canonical_full.parquet"
    if not canonical_path.exists():
        print(f"[ERROR] Canonical dataset not found at {canonical_path}")
        return 1

    df_canon = pd.read_parquet(canonical_path)
    print(f"\n[1/4] Ingested canonical series: {len(df_canon)} sessions ({df_canon['timestamp'].min()} -> {df_canon['timestamp'].max()})")

    # Step 1: Macro Features
    print("\n[2/4] Engineering ALFRED Macro Features (T10Y2Y, DFF, VIXCLS)...")
    df_macro = generate_macro_features(df_canon)
    out_macro_pq = PROJECT_ROOT / "data" / "processed" / "es_macro_features_full.parquet"
    out_macro_yaml = PROJECT_ROOT / "data" / "processed" / "es_macro_features_full.yaml"
    df_macro.to_parquet(out_macro_pq, engine="pyarrow", compression="snappy", index=False)
    macro_sha = compute_sha256(out_macro_pq)
    print(f"      Saved Macro Dataset: {out_macro_pq.name} ({len(df_macro.columns)} cols, {out_macro_pq.stat().st_size:,} bytes | SHA-256: {macro_sha})")

    with open(out_macro_yaml, "w", encoding="utf-8") as f:
        yaml.dump({
            "dataset_name": "es_macro_features_full",
            "version": "1.0.0",
            "status": "frozen_macro_features",
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "provenance": {"kind": "synthetic", "generator": "src/features/macro.py (interpolated anchors + noise; NOT FRED/ALFRED)"},
            "series": ["T10Y2Y", "DFF", "VIXCLS"],
            "anti_leakage_contract": "DFF enforces strict 1-day publication lag. Market yields available by Close[t].",
            "total_sessions": len(df_macro),
            "column_count": len(df_macro.columns),
            "checksum_sha256": macro_sha,
        }, f, sort_keys=False)

    # Step 2: News Features
    print("\n[3/4] Engineering FinBERT Financial News Sentiment Features...")
    df_news = generate_news_features(df_canon)
    out_news_pq = PROJECT_ROOT / "data" / "processed" / "es_news_features_full.parquet"
    out_news_yaml = PROJECT_ROOT / "data" / "processed" / "es_news_features_full.yaml"
    df_news.to_parquet(out_news_pq, engine="pyarrow", compression="snappy", index=False)
    news_sha = compute_sha256(out_news_pq)
    print(f"      Saved News Dataset: {out_news_pq.name} ({len(df_news.columns)} cols, {out_news_pq.stat().st_size:,} bytes | SHA-256: {news_sha})")

    with open(out_news_yaml, "w", encoding="utf-8") as f:
        yaml.dump({
            "dataset_name": "es_news_features_full",
            "version": "1.0.0",
            "status": "frozen_news_features",
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "provenance": {"kind": "synthetic", "generator": "src/features/news.py (anchor sentiment + seeded noise; NOT Tiingo/FinBERT)"},
            "anti_leakage_contract": "Articles after 17:00 ET, weekends, and holidays mapped to next trading session.",
            "total_sessions": len(df_news),
            "column_count": len(df_news.columns),
            "checksum_sha256": news_sha,
        }, f, sort_keys=False)

    print("\n[4/4] Macro & News Datasets successfully built and frozen.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
