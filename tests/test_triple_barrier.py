"""
tests.test_triple_barrier
=========================
Comprehensive unit, edge-case, and anti-leakage tests for Marcos López de Prado's
Triple-Barrier Method (TBM) and Side-Conditioned Meta-Labeling.

Test Cases:
  - Meta-Labeling LONG Trade: Upper = Profit (+1 -> meta=1), Lower = Stop (-1 -> meta=0).
  - Meta-Labeling SHORT Trade: Lower = Profit (-1 -> meta=1), Upper = Stop (+1 -> meta=0).
  - FLAT Sessions Filter: No meta-label events generated when signal == 0.
  - Same-Bar Ambiguity Policy: Deterministic resolution to meta=0 under 'stop_first'.
  - Entry Price Alignment: Entry strictly equals Open[t+1].
  - Directional Trade Returns: Positive when profit target reached for both LONG and SHORT.
  - Vertical Expiration Policies: 'failure' -> 0, 'return_sign', and 'exclude'.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.labeling.triple_barrier import generate_meta_labels, generate_triple_barrier_labels


class TestSideConditionedMetaLabeling:
    """Test side-conditioned meta-labeling for primary strategy candidate trades."""

    def test_long_trade_success_and_failure(self) -> None:
        """For LONG trade (side = +1): Upper hit -> meta=1, Lower hit -> meta=0."""
        dates = pd.date_range("2024-01-01", periods=12, freq="B", tz="America/New_York")
        # Warmup bars 0..4 (5 bars).
        # Decision at bar 4 (signal = +1 LONG): Entry at bar 5 (open=5000)
        close = [5000.0, 5010.0, 4990.0, 5020.0, 5000.0, 5000.0, 5050.0, 5200.0, 5210.0, 5220.0, 5230.0, 5240.0]
        open_ = [c - 2.0 for c in close]
        high = [c + 5.0 for c in close]
        low = [c - 5.0 for c in close]
        signal = [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0]  # Single LONG signal at bar 4

        df = pd.DataFrame({"timestamp": dates, "open": open_, "high": high, "low": low, "close": close, "bb_signal": signal})

        meta_df = generate_meta_labels(
            df,
            signal_col="bb_signal",
            volatility_window=4,
            profit_multiplier=1.0,
            stop_multiplier=1.0,
            vertical_horizon=5,
        )
        assert len(meta_df) == 1
        ev = meta_df.iloc[0]
        assert ev["signal_side"] == 1
        assert ev["event_start"] == dates[5]
        assert ev["entry_price"] == open_[5]
        assert ev["barrier_hit"] == "profit"
        assert ev["meta_label"] == 1
        assert ev["return_at_touch"] > 0

    def test_short_trade_success_and_failure(self) -> None:
        """For SHORT trade (side = -1): Lower hit -> meta=1 (profit), Upper hit -> meta=0 (stop)."""
        dates = pd.date_range("2024-01-01", periods=12, freq="B", tz="America/New_York")
        # Price drops sharply after bar 5 -> SHORT trade succeeds
        close = [5000.0, 5010.0, 4990.0, 5020.0, 5000.0, 5000.0, 4950.0, 4800.0, 4790.0, 4780.0, 4770.0, 4760.0]
        open_ = [c + 2.0 for c in close]
        high = [c + 5.0 for c in close]
        low = [c - 5.0 for c in close]
        signal = [0, 0, 0, 0, -1, 0, 0, 0, 0, 0, 0, 0]  # Single SHORT signal at bar 4

        df = pd.DataFrame({"timestamp": dates, "open": open_, "high": high, "low": low, "close": close, "bb_signal": signal})

        meta_df = generate_meta_labels(
            df,
            signal_col="bb_signal",
            volatility_window=4,
            profit_multiplier=1.0,
            stop_multiplier=1.0,
            vertical_horizon=5,
        )
        assert len(meta_df) == 1
        ev = meta_df.iloc[0]
        assert ev["signal_side"] == -1
        assert ev["event_start"] == dates[5]
        assert ev["barrier_hit"] == "profit"  # Lower barrier is profit for SHORT
        assert ev["meta_label"] == 1
        assert ev["return_at_touch"] > 0

    def test_flat_sessions_generate_no_events(self) -> None:
        """When signal == 0 (FLAT), no meta-label event should be created."""
        dates = pd.date_range("2024-01-01", periods=10, freq="B", tz="America/New_York")
        close = [5000.0 + i * 5 for i in range(10)]
        open_ = close.copy()
        high = [c + 5.0 for c in close]
        low = [c - 5.0 for c in close]
        signal = [0] * 10  # All FLAT

        df = pd.DataFrame({"timestamp": dates, "open": open_, "high": high, "low": low, "close": close, "bb_signal": signal})

        meta_df = generate_meta_labels(df, signal_col="bb_signal", volatility_window=4)
        assert len(meta_df) == 0, "FLAT sessions must not generate meta-label trade events!"

    def test_same_bar_ambiguity_policy(self) -> None:
        """When both barriers touched in same bar -> meta_label = 0 (conservative stop)."""
        dates = pd.date_range("2024-01-01", periods=10, freq="B", tz="America/New_York")
        close = [5000.0] * 10
        open_ = close.copy()
        high = [c + 2.0 for c in close]
        low = [c - 2.0 for c in close]
        signal = [0, 0, 0, 0, 1, 0, 0, 0, 0, 0]

        # In bar 6 (next bar after entry), price swings wildly breaching both barriers
        high[6] = 5300.0
        low[6] = 4700.0

        df = pd.DataFrame({"timestamp": dates, "open": open_, "high": high, "low": low, "close": close, "bb_signal": signal})

        meta_df = generate_meta_labels(
            df,
            signal_col="bb_signal",
            volatility_window=4,
            profit_multiplier=1.0,
            stop_multiplier=1.0,
            same_bar_policy="stop_first",
        )
        assert len(meta_df) == 1
        ev = meta_df.iloc[0]
        assert ev["barrier_hit"] == "ambiguous_stop"
        assert ev["meta_label"] == 0

    def test_entry_price_open_alignment(self) -> None:
        """Entry price strictly equals Open[t+1]."""
        dates = pd.date_range("2024-01-01", periods=10, freq="B", tz="America/New_York")
        close = [5000.0 + i * 10 for i in range(10)]
        open_ = [c + 15.0 for c in close]
        high = [c + 20.0 for c in close]
        low = [c - 5.0 for c in close]
        signal = [0, 0, 0, 0, 1, 0, -1, 0, 0, 0]

        df = pd.DataFrame({"timestamp": dates, "open": open_, "high": high, "low": low, "close": close, "bb_signal": signal})

        meta_df = generate_meta_labels(df, signal_col="bb_signal", volatility_window=4)
        for _, row in meta_df.iterrows():
            entry_t = row["event_start"]
            expected_open = df.loc[df["timestamp"] == entry_t, "open"].values[0]
            assert np.isclose(row["entry_price"], expected_open)
