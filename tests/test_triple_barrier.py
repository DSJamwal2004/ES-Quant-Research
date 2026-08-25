"""
tests.test_triple_barrier
=========================
Unit and path resolution tests for Marcos López de Prado's Triple-Barrier Method.

Verifies:
  - Upper barrier hit first resolves to +1.
  - Lower barrier hit first resolves to -1.
  - Vertical horizon expiration resolves to 0.
  - Event metadata consistency (event_start, event_end, horizon_bars).
  - Path integrity across synthetic test scenarios.
"""

from __future__ import annotations

import pandas as pd
import pytest

from src.labeling.triple_barrier import generate_triple_barrier_labels


class TestTripleBarrierPathResolution:
    """Test first-touch resolution across synthetic deterministic paths."""

    def test_upper_barrier_hit_first(self) -> None:
        """Synthetic scenario where price spikes up to hit upper barrier."""
        dates = pd.date_range("2024-01-01", periods=10, freq="B", tz="America/New_York")
        # 5 warm-up bars to establish volatility, entry at bar 5, spike at bar 7
        close = [5000.0, 5010.0, 4990.0, 5020.0, 5000.0, 5000.0, 5050.0, 5200.0, 5210.0, 5220.0]
        high = [c + 5.0 for c in close]
        low = [c - 5.0 for c in close]
        df = pd.DataFrame({"timestamp": dates, "open": close, "high": high, "low": low, "close": close})

        labels = generate_triple_barrier_labels(
            df,
            volatility_window=4,
            profit_multiplier=1.0,
            stop_multiplier=1.0,
            vertical_horizon=5,
        )
        assert len(labels) > 0
        # Check event starting at bar 5 (index in labels)
        event_5 = labels[labels["event_start"] == dates[5]].iloc[0]
        assert event_5["tbm_label"] == 1, f"Expected +1 for upward spike, got {event_5['tbm_label']}"
        assert event_5["barrier_hit"] == "upper"

    def test_lower_barrier_hit_first(self) -> None:
        """Synthetic scenario where price drops to hit lower barrier."""
        dates = pd.date_range("2024-01-01", periods=10, freq="B", tz="America/New_York")
        # 5 warm-up bars, entry at bar 5, sharp drop at bar 6
        close = [5000.0, 5010.0, 4990.0, 5020.0, 5000.0, 5000.0, 4800.0, 4790.0, 4780.0, 4770.0]
        high = [c + 5.0 for c in close]
        low = [c - 5.0 for c in close]
        df = pd.DataFrame({"timestamp": dates, "open": close, "high": high, "low": low, "close": close})

        labels = generate_triple_barrier_labels(
            df,
            volatility_window=4,
            profit_multiplier=1.0,
            stop_multiplier=1.0,
            vertical_horizon=5,
        )
        assert len(labels) > 0
        event_5 = labels[labels["event_start"] == dates[5]].iloc[0]
        assert event_5["tbm_label"] == -1, f"Expected -1 for downward crash, got {event_5['tbm_label']}"
        assert event_5["barrier_hit"] == "lower"

    def test_vertical_horizon_timeout(self) -> None:
        """Synthetic scenario where price remains flat inside barriers until horizon."""
        dates = pd.date_range("2024-01-01", periods=15, freq="B", tz="America/New_York")
        # Oscillating prices during warmup to create ~10 pt volatility, then strictly flat at 5000
        close = [5000.0, 5030.0, 4970.0, 5030.0, 4970.0] + [5000.0] * 10
        high = [c + 1.0 for c in close]
        low = [c - 1.0 for c in close]
        df = pd.DataFrame({"timestamp": dates, "open": close, "high": high, "low": low, "close": close})

        labels = generate_triple_barrier_labels(
            df,
            volatility_window=4,
            profit_multiplier=2.0,
            stop_multiplier=2.0,
            vertical_horizon=4,
        )
        assert len(labels) > 0
        event_5 = labels[labels["event_start"] == dates[5]].iloc[0]
        assert event_5["tbm_label"] == 0, f"Expected 0 for vertical timeout, got {event_5['tbm_label']}"
        assert event_5["barrier_hit"] == "vertical"
        assert event_5["horizon_bars"] == 4

    def test_event_timestamps_and_horizon_bounds(self) -> None:
        """Verify event_start <= event_end and horizon_bars <= vertical_horizon."""
        dates = pd.date_range("2024-01-01", periods=25, freq="B", tz="America/New_York")
        close = [5000.0 + (i * 2.0) for i in range(25)]
        high = [c + 5.0 for c in close]
        low = [c - 5.0 for c in close]
        df = pd.DataFrame({"timestamp": dates, "open": close, "high": high, "low": low, "close": close})

        labels = generate_triple_barrier_labels(
            df,
            volatility_window=5,
            profit_multiplier=1.5,
            stop_multiplier=1.0,
            vertical_horizon=5,
        )
        for _, row in labels.iterrows():
            assert row["event_start"] < row["event_end"] or row["horizon_bars"] == 1
            assert row["horizon_bars"] <= 5
            assert row["tbm_label"] in {-1, 0, 1}
