"""
src.strategy.donchian
=====================
Authoritative Implementation of Protocol 2.0 20-Day Donchian Trend Breakout Strategy.

Strategy Mechanics:
-------------------
1. Decision Timing:
   - Evaluated strictly at the CLOSE of trading session t.
   - Long Signal (+1): Close[t] > max(High[t-1 ... t-20])
   - Short Signal (-1): Close[t] < min(Low[t-1 ... t-20])
   - Flat (0): Otherwise

2. Execution Timing:
   - Order executes at the OPEN of trading session t+1 (Market-on-Open).
   - Execution signal is shifted by exactly 1 trading session.

3. Anti-Leakage Contract:
   - Rolling lookback ignores session t high/low when computing channel boundaries (shift(1)).
   - No forward-looking bias or intraday lookahead.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence
import numpy as np
import pandas as pd


@dataclass(frozen=True)
class DonchianStrategyConfig:
    """Configuration for Donchian Breakout Strategy."""
    lookback: int = 20
    high_col: str = "high"
    low_col: str = "low"
    close_col: str = "close"


class DonchianBreakoutStrategy:
    """Authoritative Protocol 2.0 20-Day Donchian Trend Breakout Strategy Engine."""

    def __init__(self, config: DonchianStrategyConfig | None = None) -> None:
        self.config = config or DonchianStrategyConfig()

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Generate deterministic Donchian Breakout signals on OHLCV DataFrame.

        Parameters
        ----------
        df : pd.DataFrame
            Market data containing High, Low, and Close columns.

        Returns
        -------
        pd.DataFrame
            DataFrame with columns:
              - `donchian_upper`: Trailing 20-day high (excluding current bar)
              - `donchian_lower`: Trailing 20-day low (excluding current bar)
              - `donchian_signal`: Signal decided at Close[t] (+1, -1, 0)
              - `donchian_execution_signal`: Executable position at Open[t+1]
        """
        for col in [self.config.high_col, self.config.low_col, self.config.close_col]:
            if col not in df.columns:
                raise KeyError(f"Required column '{col}' missing from DataFrame.")

        high_s = df[self.config.high_col]
        low_s = df[self.config.low_col]
        close_s = df[self.config.close_col]
        L = self.config.lookback

        # Compute trailing rolling channel strictly prior to bar t
        upper_channel = high_s.rolling(window=L).max().shift(1)
        lower_channel = low_s.rolling(window=L).min().shift(1)

        # Signal evaluated at Close[t]
        signal = pd.Series(0, index=df.index, dtype="int64", name="donchian_signal")
        signal[close_s > upper_channel] = 1
        signal[close_s < lower_channel] = -1

        # Execution signal at Open[t+1]
        execution_signal = signal.shift(1).fillna(0).astype("int64")
        execution_signal.name = "donchian_execution_signal"

        return pd.DataFrame(
            {
                "donchian_upper": upper_channel,
                "donchian_lower": lower_channel,
                "donchian_signal": signal,
                "donchian_execution_signal": execution_signal,
            },
            index=df.index,
        )


def generate_donchian_signals(
    df: pd.DataFrame,
    lookback: int = 20,
    high_col: str = "high",
    low_col: str = "low",
    close_col: str = "close",
) -> pd.DataFrame:
    """Convenience function to generate Donchian Breakout signals."""
    cfg = DonchianStrategyConfig(lookback=lookback, high_col=high_col, low_col=low_col, close_col=close_col)
    strategy = DonchianBreakoutStrategy(config=cfg)
    return strategy.generate_signals(df)


def add_donchian_signals(
    df: pd.DataFrame,
    lookback: int = 20,
    high_col: str = "high",
    low_col: str = "low",
    close_col: str = "close",
) -> pd.DataFrame:
    """Append Donchian Breakout signal columns to market DataFrame."""
    out = df.copy()
    sig_df = generate_donchian_signals(out, lookback=lookback, high_col=high_col, low_col=low_col, close_col=close_col)
    for col in sig_df.columns:
        out[col] = sig_df[col]
    return out
