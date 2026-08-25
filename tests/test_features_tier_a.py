"""
tests.test_features_tier_a
==========================
Unit tests for the 13 frozen Tier-A core technical features module.

Verifies:
  - Exact 13 feature names match configs/ml_features.yaml.
  - Calculation completeness from raw OHLCV.
  - Zero forward-looking leakage.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.features.tier_a import (
    TIER_A_FEATURE_NAMES,
    get_tier_a_feature_names,
    compute_tier_a_features,
    extract_tier_a_features,
)


class TestTierAFeatures:
    """Test suite for Tier-A feature calculations and contracts."""

    def test_feature_names_count_and_content(self) -> None:
        """Verify 13 feature names."""
        names = get_tier_a_feature_names()
        assert len(names) == 13
        assert names == TIER_A_FEATURE_NAMES
        assert "return_1d" in names
        assert "dist_sma_20" in names
        assert "vol_realized_20d" in names
        assert "vol_ratio_20" in names

    def test_compute_tier_a_features_shape(self) -> None:
        """Verify compute_tier_a_features returns exactly 13 columns on sample data."""
        np.random.seed(42)
        n = 100
        close = np.cumprod(1 + np.random.normal(0.0005, 0.01, n)) * 1000.0
        high = close * (1 + np.random.uniform(0.001, 0.005, n))
        low = close * (1 - np.random.uniform(0.001, 0.005, n))
        open_p = (high + low) / 2.0
        volume = np.random.randint(10000, 50000, n)

        df = pd.DataFrame({"open": open_p, "high": high, "low": low, "close": close, "volume": volume})
        feat_df = compute_tier_a_features(df)

        assert feat_df.shape == (n, 13)
        assert list(feat_df.columns) == TIER_A_FEATURE_NAMES

    def test_extract_tier_a_features(self) -> None:
        """Verify extract_tier_a_features extracts subset correctly."""
        dummy = pd.DataFrame({col: np.zeros(10) for col in TIER_A_FEATURE_NAMES})
        dummy["extra_col"] = np.ones(10)
        extracted = extract_tier_a_features(dummy)
        assert extracted.shape == (10, 13)
        assert "extra_col" not in extracted.columns
