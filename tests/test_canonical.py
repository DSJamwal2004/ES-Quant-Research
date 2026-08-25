"""
tests.test_canonical
====================
Automated quality and mathematical tests for the frozen canonical ES dataset
(data/processed/es_daily_canonical.parquet).

Verifies:
- Parquet artifact exists, loads cleanly, and matches metadata sidecar.
- Canonical schema adherence (types, columns, America/New_York timezone).
- Temporal ordering (strictly monotonic increasing, zero duplicates).
- OHLC consistency (high >= open/close, low <= open/close, high >= low).
- Mathematical integrity of simple and log return calculations.
- SHA-256 checksum match against data/processed/es_daily_canonical.yaml.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from src.data.config_loader import PROJECT_ROOT


CANONICAL_PARQUET = PROJECT_ROOT / "data" / "processed" / "es_daily_canonical.parquet"
CANONICAL_YAML = PROJECT_ROOT / "data" / "processed" / "es_daily_canonical.yaml"


class TestCanonicalDataset:
    """Validation test suite for the frozen canonical ES dataset."""

    @pytest.fixture(autouse=True)
    def setup_df(self) -> None:
        assert CANONICAL_PARQUET.exists(), (
            f"Canonical dataset not found at {CANONICAL_PARQUET}. "
            "Run scripts/build_canonical_dataset.py first."
        )
        self.df = pd.read_parquet(CANONICAL_PARQUET)

    def test_canonical_parquet_exists_and_has_rows(self) -> None:
        assert isinstance(self.df, pd.DataFrame)
        assert len(self.df) == 42, f"Expected 42 sessions, got {len(self.df)}"

    def test_canonical_schema_and_types(self) -> None:
        expected_cols = ["timestamp", "open", "high", "low", "close", "volume"]
        assert list(self.df.columns) == expected_cols, f"Mismatch in canonical columns: {self.df.columns}"

        # Types
        assert str(self.df["timestamp"].dt.tz) == "America/New_York", "Timestamp must be America/New_York"
        assert self.df["open"].dtype == "float64"
        assert self.df["high"].dtype == "float64"
        assert self.df["low"].dtype == "float64"
        assert self.df["close"].dtype == "float64"
        assert self.df["volume"].dtype == "int64"

    def test_canonical_strictly_monotonic_ascending_timestamps(self) -> None:
        assert self.df["timestamp"].is_monotonic_increasing, "Timestamps are not strictly ascending"

    def test_canonical_no_duplicate_timestamps(self) -> None:
        assert self.df.duplicated(subset=["timestamp"]).sum() == 0, "Duplicate timestamps found"

    def test_canonical_no_missing_or_infinite_prices(self) -> None:
        assert self.df.isnull().sum().sum() == 0, "Null values found in canonical dataset"
        numeric_cols = ["open", "high", "low", "close", "volume"]
        assert not np.isinf(self.df[numeric_cols].to_numpy()).any(), "Infinite values found"

    def test_canonical_ohlc_consistency(self) -> None:
        assert (self.df["high"] >= self.df["open"]).all(), "high < open violation"
        assert (self.df["high"] >= self.df["close"]).all(), "high < close violation"
        assert (self.df["low"] <= self.df["open"]).all(), "low > open violation"
        assert (self.df["low"] <= self.df["close"]).all(), "low > close violation"
        assert (self.df["high"] >= self.df["low"]).all(), "high < low violation"
        assert (self.df["open"] > 0).all(), "Non-positive open"
        assert (self.df["close"] > 0).all(), "Non-positive close"
        assert (self.df["volume"] > 0).all(), "Non-positive volume"

    def test_canonical_returns_mathematical_identity(self) -> None:
        simple_ret = self.df["close"].pct_change().dropna()
        log_ret = np.log(self.df["close"] / self.df["close"].shift(1)).dropna()

        # log(1 + R) == r
        diff = (log_ret - np.log(1 + simple_ret)).abs().max()
        assert diff < 1e-12, f"Mathematical return identity failed: max diff = {diff}"

        # No extreme return anomalies (> 15% in daily ES is suspicious for regular trading)
        assert (log_ret.abs() < 0.15).all(), "Extreme return anomaly detected"

    def test_canonical_metadata_yaml_consistency(self) -> None:
        assert CANONICAL_YAML.exists(), f"Metadata sidecar not found at {CANONICAL_YAML}"
        with open(CANONICAL_YAML, "r", encoding="utf-8") as f:
            meta = yaml.safe_load(f)

        assert meta["dataset_name"] == "es_daily_canonical"
        assert meta["status"] == "frozen_canonical"
        assert meta["temporal"]["total_sessions"] == len(self.df)
        assert meta["source"]["primary_provider"] == "QuantConnect"
        assert meta["source"]["data_normalization_mode"] == "BACKWARDS_RATIO"

        # Checksum verification
        sha256 = hashlib.sha256(CANONICAL_PARQUET.read_bytes()).hexdigest()
        assert meta["artifact"]["checksum_sha256"] == sha256, (
            f"Checksum mismatch: metadata={meta['artifact']['checksum_sha256']}, actual={sha256}"
        )
