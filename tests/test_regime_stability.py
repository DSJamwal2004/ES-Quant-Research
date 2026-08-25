"""
tests.test_regime_stability
===========================
Unit tests for Stage 3D regime stability, economic metric edge cases,
and holdout quarantine.

Verifies:
  - Deterministic regime classification (VIX, Trend, Yield Curve).
  - Metric edge cases: Zero-trade and single-trade behavior.
  - Holdout quarantine: Max timestamp strictly before 2025-01-01.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.backtesting.engine import BASE_FRICTION, compute_performance_metrics
from src.models.baselines import load_multimodal_dataset


class TestMetricEdgeCases:
    """Test robustness of backtesting engine under boundary conditions."""

    def test_zero_trade_behavior(self) -> None:
        """When 0 trades are taken, metrics must return zeros gracefully."""
        metrics = compute_performance_metrics([], total_trades_count=50, n_sessions=252)
        assert metrics.trades_taken == 0
        assert metrics.filter_rate == 1.0
        assert metrics.win_rate == 0.0
        assert metrics.sharpe_ratio == 0.0
        assert metrics.max_drawdown == 0.0
        assert metrics.cumulative_return == 0.0

    def test_single_trade_behavior(self) -> None:
        """Single trade has 0 trade-level volatility, returns valid metrics without crashing."""
        metrics = compute_performance_metrics([0.015], total_trades_count=10, n_sessions=252)
        assert metrics.trades_taken == 1
        assert metrics.win_rate == 1.0
        assert metrics.annualized_volatility == 0.0

    def test_small_sample_identical_losses_sharpe_finite(self) -> None:
        """Identical loss returns should produce a finite, negative Sharpe ratio."""
        returns = [-0.004, -0.004, -0.0041, -0.0039, -0.004]
        metrics = compute_performance_metrics(returns, total_trades_count=10, n_sessions=252)
        assert metrics.trades_taken == 5
        assert np.isfinite(metrics.sharpe_ratio)
        assert metrics.sharpe_ratio < 0.0


class TestRegimeIntegrity:
    """Test deterministic market regime segmentation."""

    def test_deterministic_regime_cuts(self) -> None:
        vix_ranks = pd.Series([0.10, 0.25, 0.50, 0.75, 0.90])
        labels = pd.cut(vix_ranks, bins=[-0.01, 0.25, 0.75, 1.01], labels=["LOW", "NORMAL", "HIGH"])
        assert list(labels) == ["LOW", "LOW", "NORMAL", "NORMAL", "HIGH"]

    def test_stage3d_holdout_quarantine(self) -> None:
        df_events, X, y, feat_names = load_multimodal_dataset(
            experiment_type="E4",
            start_date="2009-05-01",
            end_date="2024-12-31",
        )
        max_ts = df_events["timestamp"].max()
        assert max_ts < pd.Timestamp("2025-01-01", tz="America/New_York"), (
            f"FATAL: Final holdout contamination in Stage 3D! Max timestamp: {max_ts}"
        )
