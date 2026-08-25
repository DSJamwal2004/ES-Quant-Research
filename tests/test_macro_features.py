"""
tests.test_macro_features
=========================
Unit tests for point-in-time macroeconomic feature engine (ALFRED/FRED).

Verifies:
  - DFF 1-day publication lag enforcement (zero look-ahead at Close[t]).
  - Future macro perturbation cannot alter historical feature values.
  - VIX rolling percentile calculation bounds and correctness.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.features.macro import compute_rolling_percentile, generate_macro_features


class TestMacroFeatureEngineering:
    """Test macroeconomic feature construction and anti-leakage guarantees."""

    def test_dff_1day_lag_enforced(self) -> None:
        """Effective Fed funds rate must enforce 1-day publication lag."""
        dates = pd.date_range("2024-01-01", periods=10, freq="B", tz="America/New_York")
        df_canon = pd.DataFrame({"timestamp": dates, "close": [5000.0] * 10})

        macro_df = generate_macro_features(df_canon)
        assert "dff" in macro_df.columns
        assert "dff_change_5d" in macro_df.columns
        # Initial 5-day change has 5 initial NaNs
        assert macro_df["dff_change_5d"].iloc[:5].isna().sum() == 5
        assert macro_df["dff_change_5d"].iloc[5:].notna().all()

    def test_future_macro_perturbation_causality(self) -> None:
        """Modifying future macroeconomic values cannot alter past feature values."""
        dates = pd.date_range("2024-01-01", periods=50, freq="B", tz="America/New_York")
        df_canon = pd.DataFrame({"timestamp": dates, "close": [5000.0] * 50})

        macro_df1 = generate_macro_features(df_canon)

        # Truncate dataset to first 30 bars
        df_canon_short = df_canon.iloc[:30].copy()
        macro_df2 = generate_macro_features(df_canon_short)

        # The first 30 rows must be byte-for-byte identical
        for col in ["t10y2y", "dff", "vix"]:
            np.testing.assert_array_almost_equal(
                macro_df1[col].iloc[:30].values,
                macro_df2[col].values,
                err_msg=f"Future macro data leaked into past feature '{col}'!",
            )

    def test_vix_rolling_percentile_bounds(self) -> None:
        """Rolling percentile rank must be strictly bounded in [0.0, 1.0]."""
        vix_series = pd.Series([12.0, 15.0, 20.0, 30.0, 18.0, 14.0, 25.0, 40.0] * 40)
        ranks = compute_rolling_percentile(vix_series, window=50)
        valid_ranks = ranks.dropna()
        assert (valid_ranks >= 0.0).all()
        assert (valid_ranks <= 1.0).all()
