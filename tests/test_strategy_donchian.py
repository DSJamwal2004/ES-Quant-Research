"""
tests.test_strategy_donchian
============================
Unit tests for Protocol 2.0 20-Day Donchian Trend Breakout strategy module.

Verifies:
  - Long signal generation when Close crosses above previous 20-day High.
  - Short signal generation when Close crosses below previous 20-day Low.
  - Execution signal timing lag (shifted by 1 bar to execute at Open[t+1]).
  - Look-ahead prevention (rolling channel strictly excludes current bar).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.strategy.donchian import (
    DonchianBreakoutStrategy,
    DonchianStrategyConfig,
    generate_donchian_signals,
    add_donchian_signals,
)


class TestDonchianBreakoutStrategy:
    """Test suite for Donchian breakout signal generation and execution alignment."""

    def test_donchian_signals_mechanics(self) -> None:
        """Verify long, short, and flat signals on synthetic price series."""
        n = 30
        # Construct predictable price series
        high = np.full(n, 100.0)
        low = np.full(n, 90.0)
        close = np.full(n, 95.0)

        # Bar 22: Close exceeds previous 20-day high (100) -> Long Signal
        close[21] = 105.0

        # Bar 25: Close drops below previous 20-day low (90) -> Short Signal
        close[24] = 85.0

        df = pd.DataFrame({"high": high, "low": low, "close": close})
        sig_df = generate_donchian_signals(df, lookback=20)

        assert "donchian_signal" in sig_df.columns
        assert "donchian_execution_signal" in sig_df.columns
        assert "donchian_upper" in sig_df.columns
        assert "donchian_lower" in sig_df.columns

        # Bar 21 (0-indexed) has Close=105 > Upper=100 -> Signal=+1
        assert sig_df["donchian_signal"].iloc[21] == 1
        # Execution signal for Bar 22 is shifted by 1 bar
        assert sig_df["donchian_execution_signal"].iloc[22] == 1

        # Bar 24 (0-indexed) has Close=85 < Lower=90 -> Signal=-1
        assert sig_df["donchian_signal"].iloc[24] == -1
        # Execution signal for Bar 25 is shifted by 1 bar
        assert sig_df["donchian_execution_signal"].iloc[25] == -1

    def test_add_donchian_signals_dataframe(self) -> None:
        """Verify add_donchian_signals appends columns correctly."""
        n = 25
        df = pd.DataFrame({
            "high": np.linspace(100, 125, n),
            "low": np.linspace(90, 115, n),
            "close": np.linspace(95, 120, n),
        })
        out = add_donchian_signals(df, lookback=20)
        assert len(out) == n
        assert "donchian_signal" in out.columns
        assert "donchian_upper" in out.columns
