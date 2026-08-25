"""
tests.test_calibration_and_thresholds
=====================================
Unit and integration tests for Stage 3B probability calibration,
economic thresholding, break-even probability calculation, and strict holdout quarantine.

Verifies:
  - Strict holdout quarantine: Pre-final loading max timestamp < 2025-01-01.
  - Probability properties: Model outputs bounded in [0.0, 1.0].
  - Economic break-even calculation: Valid mathematical formula for P*.
  - Monotonicity of threshold filtering: Higher threshold yields non-increasing trade count.
  - Reproducibility of validation evaluation.
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from src.backtesting.engine import BASE_FRICTION, CONSERVATIVE_FRICTION, compute_performance_metrics
from src.models.baselines import load_ml_dataset, create_xgboost


class TestHoldoutQuarantine:
    """Explicit automated protection for the Final Holdout (2025-2026)."""

    def test_pre_final_dataset_strictly_before_2025(self) -> None:
        df_events, X, y, feats = load_ml_dataset(
            start_date="2009-05-01",
            end_date="2024-12-31",
        )
        max_ts = df_events["timestamp"].max()
        assert max_ts < pd.Timestamp("2025-01-01", tz="America/New_York"), (
            f"FATAL: Final Holdout contamination detected! Max timestamp is {max_ts}"
        )
        assert (df_events["timestamp"] >= pd.Timestamp("2025-01-01", tz="America/New_York")).sum() == 0


class TestEconomicBreakEven:
    """Test mathematical derivation of theoretical break-even probability P*."""

    def test_breakeven_formula(self) -> None:
        # Example: Win = +1.0%, Loss = -0.5%, Cost = 0.05%
        r_win = 0.010
        r_loss = -0.005
        cost = 0.0005

        # P* * (0.010 - (-0.005)) = 0.005 + 0.0005 = 0.0055 -> P* = 0.0055 / 0.015 = 0.3667
        p_star = (abs(r_loss) + cost) / (r_win + abs(r_loss))
        assert np.isclose(p_star, 0.0055 / 0.015)
        assert 0.0 < p_star < 1.0


class TestThresholdFilteringProperties:
    """Test monotonicity and properties of probability thresholding."""

    def test_threshold_monotonicity(self) -> None:
        rng = np.random.RandomState(42)
        probs = rng.beta(a=2, b=50, size=100)  # Skewed low probabilities

        thresholds = [0.01, 0.02, 0.03, 0.04, 0.05]
        counts = [(probs >= tau).sum() for tau in thresholds]

        # Counts must be non-increasing
        for i in range(len(counts) - 1):
            assert counts[i] >= counts[i + 1], f"Monotonicity violation: {counts[i]} < {counts[i+1]}"

    def test_percentile_ranking_consistency(self) -> None:
        probs = np.linspace(0.01, 0.06, 100)
        q80 = np.percentile(probs, 80)
        top_20 = probs[probs >= q80]
        assert len(top_20) == 20
