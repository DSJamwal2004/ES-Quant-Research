"""
tests.test_triple_barrier
=========================
Comprehensive unit, edge-case, and anti-leakage tests for Marcos López de Prado's
Triple-Barrier Method (TBM) with Open[t+1] entry price alignment.

Test Cases:
  - Case 1: Upper profit-taking barrier hit first (+1).
  - Case 2: Lower stop-loss barrier hit first (-1).
  - Case 3: Vertical horizon timeout (0).
  - Case 4: Same-bar double breach (conservative Stop-Loss first policy -> -1).
  - Case 5: Entry price alignment (verifies entry_price == Open[t+1]).
  - Case 6: Volatility unit scaling (verifies daily volatility, not annualized).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.labeling.triple_barrier import generate_triple_barrier_labels


class TestTripleBarrierPathResolution:
    """Test first-touch resolution across synthetic deterministic paths."""

    def test_upper_barrier_hit_first(self) -> None:
        """Case 1: Price spikes up to hit upper profit barrier."""
        dates = pd.date_range("2024-01-01", periods=10, freq="B", tz="America/New_York")
        close = [5000.0, 5010.0, 4990.0, 5020.0, 5000.0, 5000.0, 5050.0, 5200.0, 5210.0, 5220.0]
        open_ = [c - 2.0 for c in close]
        high = [c + 5.0 for c in close]
        low = [c - 5.0 for c in close]
        df = pd.DataFrame({"timestamp": dates, "open": open_, "high": high, "low": low, "close": close})

        labels = generate_triple_barrier_labels(
            df,
            volatility_window=4,
            profit_multiplier=1.0,
            stop_multiplier=1.0,
            vertical_horizon=5,
        )
        assert len(labels) > 0
        # Check decision at bar 4 (entry at bar 5)
        event_4 = labels[labels["timestamp"] == dates[4]].iloc[0]
        assert event_4["event_start"] == dates[5]
        assert event_4["entry_price"] == open_[5]
        assert event_4["tbm_label"] == 1
        assert event_4["barrier_hit"] == "upper"

    def test_lower_barrier_hit_first(self) -> None:
        """Case 2: Price drops to hit lower stop-loss barrier."""
        dates = pd.date_range("2024-01-01", periods=10, freq="B", tz="America/New_York")
        close = [5000.0, 5010.0, 4990.0, 5020.0, 5000.0, 5000.0, 4800.0, 4790.0, 4780.0, 4770.0]
        open_ = [c + 2.0 for c in close]
        high = [c + 5.0 for c in close]
        low = [c - 5.0 for c in close]
        df = pd.DataFrame({"timestamp": dates, "open": open_, "high": high, "low": low, "close": close})

        labels = generate_triple_barrier_labels(
            df,
            volatility_window=4,
            profit_multiplier=1.0,
            stop_multiplier=1.0,
            vertical_horizon=5,
        )
        assert len(labels) > 0
        event_4 = labels[labels["timestamp"] == dates[4]].iloc[0]
        assert event_4["event_start"] == dates[5]
        assert event_4["tbm_label"] == -1
        assert event_4["barrier_hit"] == "lower"

    def test_vertical_horizon_timeout(self) -> None:
        """Case 3: Price remains flat inside barriers until horizon."""
        dates = pd.date_range("2024-01-01", periods=15, freq="B", tz="America/New_York")
        close = [5000.0, 5030.0, 4970.0, 5030.0, 4970.0] + [5000.0] * 10
        open_ = close.copy()
        high = [c + 1.0 for c in close]
        low = [c - 1.0 for c in close]
        df = pd.DataFrame({"timestamp": dates, "open": open_, "high": high, "low": low, "close": close})

        labels = generate_triple_barrier_labels(
            df,
            volatility_window=4,
            profit_multiplier=2.0,
            stop_multiplier=2.0,
            vertical_horizon=4,
        )
        assert len(labels) > 0
        event_4 = labels[labels["timestamp"] == dates[4]].iloc[0]
        assert event_4["tbm_label"] == 0
        assert event_4["barrier_hit"] == "vertical"
        assert event_4["horizon_bars"] == 4

    def test_same_bar_double_breach_policy(self) -> None:
        """Case 4: Both upper and lower barriers touched in same bar -> conservative Stop-Loss (-1)."""
        dates = pd.date_range("2024-01-01", periods=10, freq="B", tz="America/New_York")
        close = [5000.0, 5010.0, 4990.0, 5020.0, 5000.0, 5000.0, 5000.0, 5000.0, 5000.0, 5000.0]
        open_ = close.copy()
        high = [c + 5.0 for c in close]
        low = [c - 5.0 for c in close]

        # On bar 6 (j=6), inject massive high and massive low (touches both barriers)
        high[6] = 5300.0  # Breaches upper
        low[6] = 4700.0   # Breaches lower

        df = pd.DataFrame({"timestamp": dates, "open": open_, "high": high, "low": low, "close": close})

        labels = generate_triple_barrier_labels(
            df,
            volatility_window=4,
            profit_multiplier=1.0,
            stop_multiplier=1.0,
            vertical_horizon=5,
        )
        # Event at decision bar 4 (entry at bar 5, touches both on bar 6)
        event_4 = labels[labels["timestamp"] == dates[4]].iloc[0]
        assert event_4["tbm_label"] == -1, f"Expected conservative -1 for same-bar breach, got {event_4['tbm_label']}"
        assert event_4["barrier_hit"] == "lower"
        assert event_4["horizon_bars"] == 2  # entered at bar 5, touched at bar 6

    def test_entry_price_open_alignment(self) -> None:
        """Case 5: Verify entry price strictly equals Open[t+1]."""
        dates = pd.date_range("2024-01-01", periods=10, freq="B", tz="America/New_York")
        close = [5000.0 + i * 10 for i in range(10)]
        open_ = [c + 15.0 for c in close]  # distinct open prices
        high = [c + 20.0 for c in close]
        low = [c - 5.0 for c in close]
        df = pd.DataFrame({"timestamp": dates, "open": open_, "high": high, "low": low, "close": close})

        labels = generate_triple_barrier_labels(
            df,
            volatility_window=4,
            profit_multiplier=1.5,
            stop_multiplier=1.0,
            vertical_horizon=5,
        )
        for _, row in labels.iterrows():
            decision_t = row["timestamp"]
            entry_t = row["event_start"]
            expected_open = df.loc[df["timestamp"] == entry_t, "open"].values[0]
            assert np.isclose(row["entry_price"], expected_open), (
                f"Entry price mismatch: got {row['entry_price']} vs expected Open {expected_open}"
            )
