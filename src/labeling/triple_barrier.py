"""
src.labeling.triple_barrier
===========================
Marcos López de Prado's Triple-Barrier Method (TBM) for financial time series.

The Triple-Barrier Method labels financial observations by evaluating which of three
barriers is touched first by the future price path:
  1. Upper Barrier (Profit-Taking): P_0 * (1 + pt_multiplier * sigma_t)
  2. Lower Barrier (Stop-Loss):     P_0 * (1 - sl_multiplier * sigma_t)
  3. Vertical Barrier (Time Limit): t_0 + horizon sessions

Event Output Labels:
  +1 : Upper (profit-taking) barrier reached first.
  -1 : Lower (stop-loss) barrier reached first.
   0 : Vertical (time horizon) barrier reached without touching horizontal barriers.

CRITICAL ANTI-LEAKAGE RULE:
  - TBM labels are derived strictly from FUTURE price action (t_0 + 1 to t_0 + h).
  - TBM labels must NEVER be included as an input feature during model training.
  - Labels must be stored in a separate, isolated dataset (es_labels_prototype.parquet).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
import numpy as np
import pandas as pd

from src.features.volatility import compute_rolling_std
from src.features.returns import compute_log_returns


@dataclass
class BarrierEvent:
    """Metadata and outcome for a single Triple-Barrier event."""

    timestamp: pd.Timestamp
    event_start: pd.Timestamp
    event_end: pd.Timestamp
    entry_price: float
    exit_price: float
    upper_barrier: float
    lower_barrier: float
    barrier_hit: str  # "upper" | "lower" | "vertical"
    tbm_label: int    # +1 | -1 | 0
    return_at_touch: float
    horizon_bars: int


def generate_triple_barrier_labels(
    df: pd.DataFrame,
    price_col: str = "close",
    high_col: str = "high",
    low_col: str = "low",
    volatility_window: int = 20,
    profit_multiplier: float = 1.5,
    stop_multiplier: float = 1.0,
    vertical_horizon: int = 10,
    min_volatility: float = 0.001,
) -> pd.DataFrame:
    """
    Compute Triple-Barrier labels for all valid entry points in the dataset.

    Parameters
    ----------
    df : pd.DataFrame
        Market dataset indexed or containing 'timestamp', 'open', 'high', 'low', 'close'.
    price_col : str, default 'close'
        Entry price column.
    high_col : str, default 'high'
        Session High column for intra-bar breach evaluation.
    low_col : str, default 'low'
        Session Low column for intra-bar breach evaluation.
    volatility_window : int, default 20
        Lookback window for daily return volatility estimation.
    profit_multiplier : float, default 1.5
        Multiplier for upper barrier (pt = multiplier * sigma_t).
    stop_multiplier : float, default 1.0
        Multiplier for lower barrier (sl = multiplier * sigma_t).
    vertical_horizon : int, default 10
        Maximum holding period in trading sessions (time barrier).
    min_volatility : float, default 0.001
        Floor for daily volatility to prevent degenerate barriers.

    Returns
    -------
    pd.DataFrame
        DataFrame with columns:
          - `timestamp`: Event start timestamp (t_0)
          - `event_start`: Event start timestamp
          - `event_end`: Timestamp when first barrier was touched
          - `entry_price`: Entry price (Close_{t_0})
          - `exit_price`: Price at barrier touch
          - `upper_barrier`: Profit target price level
          - `lower_barrier`: Stop loss price level
          - `barrier_hit`: "upper", "lower", or "vertical"
          - `tbm_label`: +1, -1, or 0
          - `return_at_touch`: Fractional price return from entry to exit
          - `horizon_bars`: Number of elapsed bars from t_0 to exit
    """
    required_cols = [price_col, high_col, low_col]
    for c in required_cols:
        if c not in df.columns:
            raise KeyError(f"Required column '{c}' missing from DataFrame.")

    # Ensure timestamp column exists
    if "timestamp" not in df.columns:
        if isinstance(df.index, pd.DatetimeIndex):
            timestamps = pd.Series(df.index, name="timestamp")
        else:
            raise KeyError("DataFrame must contain a 'timestamp' column or DatetimeIndex.")
    else:
        timestamps = df["timestamp"]

    n = len(df)
    log_ret = compute_log_returns(df[price_col], periods=1)
    daily_vol = compute_rolling_std(log_ret, window=volatility_window, annualize=False)
    # Clip volatility to avoid zero-width barriers
    daily_vol = daily_vol.clip(lower=min_volatility)

    events: list[BarrierEvent] = []

    for i in range(n):
        t_0 = timestamps.iloc[i]
        p_0 = float(df[price_col].iloc[i])
        sigma_t = daily_vol.iloc[i]

        # Cannot form barriers without valid prior volatility
        if pd.isna(sigma_t):
            continue

        # If remaining path is 0 bars (last row), cannot evaluate future path
        if i >= n - 1:
            continue

        # Define horizontal barriers
        pt_dist = p_0 * profit_multiplier * sigma_t
        sl_dist = p_0 * stop_multiplier * sigma_t
        upper_barrier = p_0 + pt_dist
        lower_barrier = p_0 - sl_dist

        # Maximum lookahead index
        max_idx = min(i + vertical_horizon, n - 1)

        hit_type: str | None = None
        touch_idx: int = max_idx
        exit_price: float = float(df[price_col].iloc[max_idx])

        # Step through future path from i + 1 to max_idx
        for j in range(i + 1, max_idx + 1):
            bar_high = float(df[high_col].iloc[j])
            bar_low = float(df[low_col].iloc[j])
            bar_close = float(df[price_col].iloc[j])

            hit_upper = bar_high >= upper_barrier
            hit_lower = bar_low <= lower_barrier

            if hit_upper and hit_lower:
                # Both hit on same bar — evaluate conservative stop-loss
                hit_type = "lower"
                touch_idx = j
                exit_price = lower_barrier
                break
            elif hit_upper:
                hit_type = "upper"
                touch_idx = j
                exit_price = upper_barrier
                break
            elif hit_lower:
                hit_type = "lower"
                touch_idx = j
                exit_price = lower_barrier
                break

        # If neither touched by vertical horizon, vertical barrier triggered
        if hit_type is None:
            hit_type = "vertical"
            touch_idx = max_idx
            exit_price = float(df[price_col].iloc[max_idx])

        # Map to discrete labels
        if hit_type == "upper":
            label = 1
        elif hit_type == "lower":
            label = -1
        else:
            label = 0

        t_end = timestamps.iloc[touch_idx]
        ret_at_touch = (exit_price - p_0) / p_0
        elapsed_bars = touch_idx - i

        events.append(BarrierEvent(
            timestamp=t_0,
            event_start=t_0,
            event_end=t_end,
            entry_price=p_0,
            exit_price=exit_price,
            upper_barrier=upper_barrier,
            lower_barrier=lower_barrier,
            barrier_hit=hit_type,
            tbm_label=label,
            return_at_touch=ret_at_touch,
            horizon_bars=elapsed_bars,
        ))

    if not events:
        return pd.DataFrame(columns=[
            "timestamp", "event_start", "event_end", "entry_price", "exit_price",
            "upper_barrier", "lower_barrier", "barrier_hit", "tbm_label",
            "return_at_touch", "horizon_bars"
        ])

    return pd.DataFrame([e.__dict__ for e in events])
