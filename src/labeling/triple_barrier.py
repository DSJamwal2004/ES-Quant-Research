"""
src.labeling.triple_barrier
===========================
Marcos López de Prado's Triple-Barrier Method (TBM) for financial time series.

Methodological & Execution Contract:
------------------------------------
1. Signal & Decision Timing:
   - Features and trading signals are evaluated at the CLOSE of trading day t.
   - The decision timestamp is timestamp[t].

2. Execution & Entry Price Alignment:
   - Orders generated at close[t] execute at the OPEN of trading day t+1 (open[t+1]).
   - Entry timestamp = timestamp[t+1].
   - Actual entry price P_entry = open[t+1].

3. Volatility-Scaled Barriers:
   - Daily volatility sigma_t (unannualized 20-day sample standard deviation of daily log returns)
     is computed up to close[t] (zero look-ahead bias).
   - Upper Barrier (Profit-Taking): U = open[t+1] * (1 + pt_multiplier * sigma_t)
   - Lower Barrier (Stop-Loss):     L = open[t+1] * (1 - sl_multiplier * sigma_t)
   - Vertical Barrier (Time Limit): vertical_end = timestamp[min(t + vertical_horizon, N-1)]

4. Same-Bar Double-Breach Policy:
   - In daily OHLC data, intra-bar sequence cannot be observed if both High >= U and Low <= L.
   - Conservative Policy: Resolve to Stop-Loss First (-1) for risk management prudence.

5. Event Labels:
   - +1 : Upper barrier reached first.
   - -1 : Lower barrier reached first.
    0 : Vertical barrier reached without horizontal touch.

CRITICAL ANTI-LEAKAGE RULE:
   - TBM labels are derived strictly from FUTURE price paths (t+1 through t+1+h).
   - TBM labels are stored in separate label datasets (es_labels_*.parquet) and
     must NEVER be treated as input features.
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

    timestamp: pd.Timestamp          # Decision timestamp (Close of t)
    event_start: pd.Timestamp        # Entry timestamp (Open of t+1)
    entry_timestamp: pd.Timestamp    # Entry timestamp (Open of t+1)
    event_end: pd.Timestamp          # Timestamp when first barrier was touched
    vertical_end: pd.Timestamp       # Timestamp of maximum holding horizon
    entry_price: float               # Open price at t+1
    exit_price: float                # Price at exit/touch
    upper_barrier: float             # Profit target price level
    lower_barrier: float             # Stop loss price level
    barrier_hit: str                 # "upper" | "lower" | "vertical"
    tbm_label: int                   # +1 | -1 | 0
    return_at_touch: float           # Percentage return (exit - entry) / entry
    horizon_bars: int                # Elapsed bars from entry to exit (>= 1)


def generate_triple_barrier_labels(
    df: pd.DataFrame,
    price_col: str = "close",
    open_col: str = "open",
    high_col: str = "high",
    low_col: str = "low",
    volatility_window: int = 20,
    profit_multiplier: float = 1.5,
    stop_multiplier: float = 1.0,
    vertical_horizon: int = 10,
    min_volatility: float = 0.001,
    require_full_horizon: bool = False,
) -> pd.DataFrame:
    """
    Compute Triple-Barrier labels strictly aligned with next-day open execution.

    Parameters
    ----------
    df : pd.DataFrame
        Market dataset containing 'timestamp', 'open', 'high', 'low', 'close'.
    price_col : str, default 'close'
        Close price column for volatility calculation.
    open_col : str, default 'open'
        Open price column for actual trade execution at t+1.
    high_col : str, default 'high'
        Session High column for intra-bar barrier evaluation.
    low_col : str, default 'low'
        Session Low column for intra-bar barrier evaluation.
    volatility_window : int, default 20
        Lookback window for DAILY return volatility estimation.
    profit_multiplier : float, default 1.5
        Multiplier for upper profit barrier (pt = multiplier * sigma_daily).
    stop_multiplier : float, default 1.0
        Multiplier for lower stop-loss barrier (sl = multiplier * sigma_daily).
    vertical_horizon : int, default 10
        Maximum holding period in trading sessions from entry.
    min_volatility : float, default 0.001
        Floor for daily volatility (0.10%) to prevent zero-width barriers.
    require_full_horizon : bool, default False
        Whether to drop entries near the end of the dataset where the full
        vertical horizon cannot be completed.

    Returns
    -------
    pd.DataFrame
        Table of labeled events with start, end, barrier prices, and labels (+1, -1, 0).
    """
    required_cols = [price_col, open_col, high_col, low_col]
    for c in required_cols:
        if c not in df.columns:
            raise KeyError(f"Required column '{c}' missing from DataFrame.")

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
    daily_vol = daily_vol.clip(lower=min_volatility)

    events: list[BarrierEvent] = []

    # Loop over decision points t (from 0 to n-2)
    # Decision made at close[t], trade enters at open[t+1]
    for t in range(n - 1):
        t_decision = timestamps.iloc[t]
        sigma_t = daily_vol.iloc[t]

        # Cannot form barriers without valid prior volatility
        if pd.isna(sigma_t):
            continue

        entry_idx = t + 1
        t_entry = timestamps.iloc[entry_idx]
        p_entry = float(df[open_col].iloc[entry_idx])

        # Barriers constructed around Open[t+1] using volatility known at Close[t]
        pt_dist = p_entry * profit_multiplier * float(sigma_t)
        sl_dist = p_entry * stop_multiplier * float(sigma_t)
        upper_barrier = p_entry + pt_dist
        lower_barrier = p_entry - sl_dist

        # Vertical barrier index (t+1 through t+vertical_horizon)
        max_idx = entry_idx + vertical_horizon - 1
        if max_idx >= n:
            if require_full_horizon:
                continue
            max_idx = n - 1

        t_vertical = timestamps.iloc[max_idx]

        hit_type: str | None = None
        touch_idx: int = max_idx
        exit_price: float = float(df[price_col].iloc[max_idx])

        # Step through price path from entry_idx (t+1) to max_idx
        for j in range(entry_idx, max_idx + 1):
            bar_high = float(df[high_col].iloc[j])
            bar_low = float(df[low_col].iloc[j])
            bar_close = float(df[price_col].iloc[j])

            hit_upper = bar_high >= upper_barrier
            hit_lower = bar_low <= lower_barrier

            if hit_upper and hit_lower:
                # Same-bar double breach: conservative Stop-Loss first policy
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

        # Vertical timeout if no horizontal barrier was hit
        if hit_type is None:
            hit_type = "vertical"
            touch_idx = max_idx
            exit_price = float(df[price_col].iloc[max_idx])

        if hit_type == "upper":
            label = 1
        elif hit_type == "lower":
            label = -1
        else:
            label = 0

        t_end = timestamps.iloc[touch_idx]
        ret_at_touch = (exit_price - p_entry) / p_entry
        # horizon_bars = number of bars held (j - entry_idx + 1)
        elapsed_bars = (touch_idx - entry_idx) + 1

        events.append(BarrierEvent(
            timestamp=t_decision,
            event_start=t_entry,
            entry_timestamp=t_entry,
            event_end=t_end,
            vertical_end=t_vertical,
            entry_price=p_entry,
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
            "timestamp", "event_start", "entry_timestamp", "event_end", "vertical_end",
            "entry_price", "exit_price", "upper_barrier", "lower_barrier",
            "barrier_hit", "tbm_label", "return_at_touch", "horizon_bars"
        ])

    return pd.DataFrame([e.__dict__ for e in events])
