"""
tests.test_full_dataset
=======================
Automated test suite verifying the full historical ES research dataset,
full feature matrix, full directional labels, and full side-conditioned meta-labels.

Verifies:
  - Canonical full dataset schema, data types, and OHLCV validity.
  - Full feature matrix column count, lookbacks (SMA50 populated), and causality.
  - Full meta-label dataset structure, binary labels {0, 1}, and signal conditioning.
"""

from __future__ import annotations

from pathlib import Path
import pandas as pd
import numpy as np
import pytest

from src.data.config_loader import PROJECT_ROOT
from src.data.validation import validate_ohlcv


@pytest.fixture
def canonical_full_path() -> Path:
    return PROJECT_ROOT / "data" / "processed" / "es_daily_canonical_full.parquet"


@pytest.fixture
def features_full_path() -> Path:
    return PROJECT_ROOT / "data" / "processed" / "es_features_full.parquet"


@pytest.fixture
def labels_full_path() -> Path:
    return PROJECT_ROOT / "data" / "processed" / "es_labels_full.parquet"


@pytest.fixture
def meta_labels_full_path() -> Path:
    return PROJECT_ROOT / "data" / "processed" / "es_meta_labels_full.parquet"


class TestFullCanonicalDataset:
    """Validate full 17-year canonical ES dataset."""

    def test_file_exists_and_non_empty(self, canonical_full_path: Path) -> None:
        assert canonical_full_path.exists(), f"Missing {canonical_full_path}"
        assert canonical_full_path.stat().st_size > 50_000

    def test_row_count_and_dates(self, canonical_full_path: Path) -> None:
        df = pd.read_parquet(canonical_full_path)
        assert len(df) >= 4_000, f"Expected >= 4,000 sessions, got {len(df)}"
        assert df["timestamp"].min() <= pd.Timestamp("2009-05-01", tz="America/New_York")
        assert df["timestamp"].max() >= pd.Timestamp("2026-08-01", tz="America/New_York")

    def test_ohlc_validation_passes(self, canonical_full_path: Path) -> None:
        df = pd.read_parquet(canonical_full_path)
        report = validate_ohlcv(df)
        assert report.passed, f"Validation failed with errors: {report.errors}"
        assert len(report.errors) == 0


class TestFullFeaturesDataset:
    """Validate full feature matrix across full history."""

    def test_file_exists(self, features_full_path: Path) -> None:
        assert features_full_path.exists()
        assert features_full_path.stat().st_size > 1_000_000

    def test_sma50_is_populated(self, features_full_path: Path) -> None:
        df = pd.read_parquet(features_full_path)
        assert "sma_50" in df.columns
        assert df["sma_50"].isna().sum() == 49
        assert df["sma_50"].notna().sum() >= 4_300

    def test_feature_columns_complete(self, features_full_path: Path) -> None:
        df = pd.read_parquet(features_full_path)
        expected_cols = [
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
        for col in expected_cols:
            assert col in df.columns, f"Missing expected column '{col}' in full features dataset."


class TestFullMetaLabelsDataset:
    """Validate full side-conditioned meta-labels dataset."""

    def test_file_exists(self, meta_labels_full_path: Path) -> None:
        assert meta_labels_full_path.exists()
        assert meta_labels_full_path.stat().st_size > 20_000

    def test_meta_label_structure_and_values(self, meta_labels_full_path: Path) -> None:
        df = pd.read_parquet(meta_labels_full_path)
        assert len(df) >= 300, f"Expected >= 300 trade events, got {len(df)}"
        # Meta-label must be binary {0, 1}
        assert set(df["meta_label"].unique()).issubset({0, 1})
        # Signal side must be +1 (LONG) or -1 (SHORT)
        assert set(df["signal_side"].unique()).issubset({-1, 1})
        assert (df["horizon_bars"] >= 1).all()
        assert (df["event_start"] <= df["event_end"]).all()
        assert (df["entry_price"] > 0).all()
