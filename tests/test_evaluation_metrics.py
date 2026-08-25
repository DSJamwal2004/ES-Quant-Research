"""
tests.test_evaluation_metrics
=============================
Unit tests for the performance evaluation metrics and statistics module.

Verifies:
  - Cumulative return calculation.
  - Maximum drawdown computation.
  - Win rate and profit factor calculations.
  - PerformanceReport serialization.
"""

from __future__ import annotations

import numpy as np
import pytest

from src.evaluation.metrics import (
    PerformanceReport,
    compute_cumulative_return,
    compute_max_drawdown,
    compute_win_rate,
    compute_profit_factor,
    evaluate_trading_performance,
)


class TestEvaluationMetrics:
    """Test suite for quantitative performance calculations."""

    def test_cumulative_return(self) -> None:
        """Verify compound return formula."""
        rets = [0.01, -0.005, 0.02]
        expected = (1.01 * 0.995 * 1.02) - 1.0
        assert round(compute_cumulative_return(rets), 6) == round(expected, 6)

    def test_max_drawdown(self) -> None:
        """Verify peak-to-trough drawdown."""
        rets = [0.10, -0.05, -0.10, 0.20]
        # Curve: 1.0 -> 1.10 -> 1.045 -> 0.9405 (peak 1.10, trough 0.9405 -> DD = (0.9405 - 1.10)/1.10 = -14.5%)
        dd = compute_max_drawdown(rets)
        assert round(dd, 4) == 0.1450

    def test_win_rate_and_profit_factor(self) -> None:
        """Verify win rate and profit factor."""
        rets = [0.02, 0.01, -0.01, 0.03]
        assert compute_win_rate(rets) == 0.75
        # Wins = 0.06, Losses = 0.01 -> PF = 6.0
        assert compute_profit_factor(rets) == 6.0

    def test_evaluate_trading_performance_report(self) -> None:
        """Verify complete PerformanceReport generation."""
        rets = [0.01, 0.02, -0.01, 0.015]
        report = evaluate_trading_performance(rets, total_candidates=10, n_sessions=252)
        assert isinstance(report, PerformanceReport)
        assert report.total_candidates == 10
        assert report.trades_taken == 4
        assert report.filter_rate == 0.60
        assert report.win_rate == 0.75
        assert isinstance(report.to_dict(), dict)
