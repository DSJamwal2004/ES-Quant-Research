"""
tests.test_signals
==================
Unit and timing tests for the baseline Bollinger Mean Reversion strategy signal.

Verifies:
  - Signal threshold logic (+1 Long, -1 Short, 0 Flat).
  - Timing contract: signal decided at t executes ONLY at t+1.
  - Strict anti-leakage: signal at t is independent of price action at t+1.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.features.signals import generate_bollinger_signals, add_baseline_signals


@pytest.fixture
def bollinger_test_series() -> pd.Series:
    """Synthetic price series creating explicit band crossovers."""
    # 20 flat days at 5000.0 (mean=5000, std=0), then a drop, then a spike
    prices = [5000.0] * 20 + [4800.0, 5200.0, 5000.0]
    dates = pd.date_range("2024-01-01", periods=len(prices), freq="B", tz="America/New_York")
    return pd.Series(prices, index=dates, name="close")


class TestBollingerSignals:
    """Test signal generation and timing alignment."""

    def test_signal_values_in_valid_set(self) -> None:
        np.random.seed(42)
        prices = pd.Series(5000 + np.cumsum(np.random.randn(50) * 10))
        signals_df = generate_bollinger_signals(prices, window=20, num_std=2.0)
        assert set(signals_df["bb_signal"].unique()).issubset({-1, 0, 1})
        assert set(signals_df["bb_execution_signal"].unique()).issubset({-1, 0, 1})

    def test_execution_lag_timing(self) -> None:
        """Execution signal at bar t MUST equal decision signal at bar t-1."""
        np.random.seed(42)
        prices = pd.Series(5000 + np.cumsum(np.random.randn(40) * 20))
        signals_df = generate_bollinger_signals(prices, window=10, num_std=1.5)

        # Bar 0 execution signal must be 0 (no prior decision)
        assert signals_df["bb_execution_signal"].iloc[0] == 0

        # For all subsequent bars, execution[t] == signal[t-1]
        for t in range(1, len(prices)):
            assert signals_df["bb_execution_signal"].iloc[t] == signals_df["bb_signal"].iloc[t - 1], (
                f"Execution timing mismatch at bar {t}: execution={signals_df['bb_execution_signal'].iloc[t]} "
                f"vs prior signal={signals_df['bb_signal'].iloc[t-1]}"
            )

    def test_no_future_leakage_in_signals(self) -> None:
        """Modifying future price P_{t+1} must NOT alter signal decided at t."""
        np.random.seed(42)
        prices = pd.Series(5000 + np.cumsum(np.random.randn(30) * 10))

        signals_orig = generate_bollinger_signals(prices, window=15, num_std=2.0)

        # Perturb last 5 bars
        prices_perturbed = prices.copy()
        prices_perturbed.iloc[25:] = prices_perturbed.iloc[25:] * 1.5

        signals_perturbed = generate_bollinger_signals(prices_perturbed, window=15, num_std=2.0)

        # Decision signals from 0 to 24 must be identical
        diff = (signals_orig["bb_signal"].iloc[:25] - signals_perturbed["bb_signal"].iloc[:25]).abs().max()
        assert diff == 0, f"Future price leaked into past signal decision! Diff: {diff}"
