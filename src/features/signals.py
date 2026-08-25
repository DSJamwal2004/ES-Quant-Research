"""
src.features.signals
====================
Deterministic baseline signal generation engine for ES futures.

Implements:
  - Bollinger Band Mean Reversion Strategy (Primary Baseline Signal)

Signal Definition:
  - Long  (+1) : Close_t < LowerBand_t
  - Short (-1) : Close_t > UpperBand_t
  - Flat   (0) : otherwise

Timing & Execution Contract:
  - Signals are generated at the close of trading session t (end-of-day).
  - An order generated at session t can ONLY be executed at session t+1 open (Open_{t+1}).
  - We explicitly define both:
      1. `bb_signal`: Signal state decided at close of session t.
      2. `bb_execution_signal`: The executable position at session t+1 (lagged by 1 bar).
"""

from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd

from src.features.technical import compute_bollinger_bands


def generate_bollinger_signals(
    prices: pd.Series,
    window: int = 20,
    num_std: float = 2.0,
) -> pd.DataFrame:
    """
    Generate deterministic Bollinger Band Mean Reversion trading signals.

    Logic:
      - Buy (Long, +1) when Close crosses below Lower Band (oversold).
      - Sell (Short, -1) when Close crosses above Upper Band (overbought).
      - Neutral (Flat, 0) otherwise.

    Parameters
    ----------
    prices : pd.Series
        Price series (Close).
    window : int, default 20
        Bollinger lookback window.
    num_std : float, default 2.0
        Standard deviation multiplier.

    Returns
    -------
    pd.DataFrame
        DataFrame with columns:
          - `bb_signal`: Decision at close of session t (+1, -1, 0)
          - `bb_execution_signal`: Executable position at open of session t+1 (lagged by 1 bar)
    """
    bb_df = compute_bollinger_bands(prices, window=window, num_std=num_std)
    close = prices
    upper = bb_df["bb_upper"]
    lower = bb_df["bb_lower"]

    # Generate signal at close of t
    signal = pd.Series(0, index=prices.index, dtype="int64", name="bb_signal")
    signal[close < lower] = 1
    signal[close > upper] = -1

    # Execution occurs at t+1 open -> shift by 1 bar
    execution_signal = signal.shift(1).fillna(0).astype("int64")
    execution_signal.name = "bb_execution_signal"

    return pd.DataFrame({
        "bb_signal": signal,
        "bb_execution_signal": execution_signal,
    }, index=prices.index)


def add_baseline_signals(
    df: pd.DataFrame,
    price_col: str = "close",
    window: int = 20,
    num_std: float = 2.0,
) -> pd.DataFrame:
    """
    Append baseline trading signals to market DataFrame.

    Parameters
    ----------
    df : pd.DataFrame
        Input dataset containing `price_col`.
    price_col : str, default 'close'
    window : int, default 20
    num_std : float, default 2.0

    Returns
    -------
    pd.DataFrame
        Copy of DataFrame with `bb_signal` and `bb_execution_signal` columns appended.
    """
    if price_col not in df.columns:
        raise KeyError(f"Price column '{price_col}' not found in DataFrame.")

    out = df.copy()
    signals_df = generate_bollinger_signals(out[price_col], window=window, num_std=num_std)
    out["bb_signal"] = signals_df["bb_signal"]
    out["bb_execution_signal"] = signals_df["bb_execution_signal"]
    return out
