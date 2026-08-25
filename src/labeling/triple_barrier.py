"""
src.labeling.triple_barrier
===========================
Side-Conditioned Meta-Labeling & Marcos López de Prado's Triple-Barrier Method.

Methodological & Meta-Labeling Architecture:
--------------------------------------------
1. Primary Strategy Trade Signals:
   - Features and baseline trading signals (e.g. Bollinger Mean Reversion) are evaluated
     at the CLOSE of trading day t (signal_timestamp = timestamp[t]).
   - Signals take values:
       +1 = LONG candidate trade
       -1 = SHORT candidate trade
        0 = FLAT (no candidate trade, NO meta-label event generated)

2. Execution & Entry Price Alignment:
   - Orders generated at close[t] execute at the OPEN of trading day t+1 (open[t+1]).
   - Entry timestamp = timestamp[t+1].
   - Actual entry price P_entry = open[t+1].

3. Side-Conditioned Barrier Construction:
   - Volatility sigma_t is the 20-day daily standard deviation known at close[t] (pre-trade).
   - For LONG trades (side = +1):
       Profit Barrier = P_entry * (1 + pt_multiplier * sigma_t)   [Upper]
       Stop Barrier   = P_entry * (1 - sl_multiplier * sigma_t)   [Lower]
   - For SHORT trades (side = -1):
       Profit Barrier = P_entry * (1 - pt_multiplier * sigma_t)   [Lower]
       Stop Barrier   = P_entry * (1 + sl_multiplier * sigma_t)   [Upper]

4. Meta-Label Target Semantics (Binary Classification for ML Meta-Model):
   - meta_label = 1 : Profit barrier hit first (Trade succeeded).
   - meta_label = 0 : Stop barrier hit first OR vertical horizon expired (Trade failed / timed out).

5. Same-Bar Double-Breach Policy:
   - When both profit and stop barriers are touched on the same daily bar (unobservable intraday sequence),
     the event is resolved conservatively to Stop-Loss first (meta_label = 0).

6. Anti-Leakage Isolation:
   - Meta-labels are derived from FUTURE price paths (t+1 through t+1+h).
   - Meta-labels are stored in dedicated datasets (es_meta_labels_*.parquet) and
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
class MetaLabelEvent:
    """Metadata and binary outcome for a side-conditioned meta-label event."""

    signal_timestamp: pd.Timestamp   # Decision timestamp (Close of t)
    signal_side: int                 # +1 (LONG) | -1 (SHORT)
    entry_timestamp: pd.Timestamp    # Entry timestamp (Open of t+1)
    entry_price: float               # Open price at t+1
    profit_barrier: float            # Target price level in direction of trade
    stop_barrier: float              # Stop loss price level against trade
    vertical_barrier: pd.Timestamp   # Max holding horizon timestamp
    event_start: pd.Timestamp        # Entry timestamp (Open of t+1)
    event_end: pd.Timestamp          # Barrier touch or exit timestamp
    exit_price: float                # Price at exit/touch
    barrier_hit: str                 # "profit" | "stop" | "vertical" | "ambiguous_stop"
    meta_label: int                  # 1 (Success) | 0 (Failure / Timeout)
    return_at_touch: float           # Directional trade return: (exit - entry)/entry for LONG, (entry - exit)/entry for SHORT
    horizon_bars: int                # Number of elapsed bars held (>= 1)


@dataclass
class BarrierEvent:
    """Metadata and outcome for raw directional Triple-Barrier event."""

    timestamp: pd.Timestamp
    event_start: pd.Timestamp
    entry_timestamp: pd.Timestamp
    event_end: pd.Timestamp
    vertical_end: pd.Timestamp
    entry_price: float
    exit_price: float
    upper_barrier: float
    lower_barrier: float
    barrier_hit: str
    tbm_label: int
    return_at_touch: float
    horizon_bars: int


def generate_meta_labels(
    df: pd.DataFrame,
    signal_col: str = "bb_signal",
    price_col: str = "close",
    open_col: str = "open",
    high_col: str = "high",
    low_col: str = "low",
    volatility_window: int = 20,
    profit_multiplier: float = 1.5,
    stop_multiplier: float = 1.0,
    vertical_horizon: int = 10,
    min_volatility: float = 0.001,
    vertical_barrier_policy: str = "failure",
    same_bar_policy: str = "stop_first",
    require_full_horizon: bool = False,
) -> pd.DataFrame:
    """
    Generate side-conditioned meta-labels for primary strategy trade candidates.

    Parameters
    ----------
    df : pd.DataFrame
        Market dataset containing timestamp, open, high, low, close, and signal_col.
    signal_col : str, default 'bb_signal'
        Column with primary strategy trade signals (+1 LONG, -1 SHORT, 0 FLAT).
    price_col : str, default 'close'
    open_col : str, default 'open'
    high_col : str, default 'high'
    low_col : str, default 'low'
    volatility_window : int, default 20
        Lookback for daily log return volatility estimation.
    profit_multiplier : float, default 1.5
        Profit target multiplier in trade direction (pt = multiplier * sigma_daily).
    stop_multiplier : float, default 1.0
        Stop loss multiplier against trade direction (sl = multiplier * sigma_daily).
    vertical_horizon : int, default 10
        Max holding horizon in trading sessions from entry.
    min_volatility : float, default 0.001
        Daily volatility floor (0.10%).
    vertical_barrier_policy : {'failure', 'return_sign', 'exclude'}, default 'failure'
        Policy for trades reaching vertical horizon without hitting profit or stop:
          - 'failure': meta_label = 0 (standard De Prado meta-labeling)
          - 'return_sign': meta_label = 1 if directional return > 0 else 0
          - 'exclude': event dropped from output
    same_bar_policy : {'stop_first', 'exclude'}, default 'stop_first'
        Policy when both profit and stop barriers are breached on same bar:
          - 'stop_first': conservative stop-loss assumption (meta_label = 0)
          - 'exclude': ambiguous event dropped from output
    require_full_horizon : bool, default False
        Whether to drop entries near the end of the dataset if vertical horizon is truncated.

    Returns
    -------
    pd.DataFrame
        DataFrame with side-conditioned meta-label events.
    """
    required_cols = [price_col, open_col, high_col, low_col]
    for c in required_cols:
        if c not in df.columns:
            raise KeyError(f"Required column '{c}' missing from DataFrame.")

    if signal_col not in df.columns:
        raise KeyError(f"Signal column '{signal_col}' missing from DataFrame.")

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
    signals = df[signal_col].astype("int64")

    events: list[MetaLabelEvent] = []

    # Step through decision points t
    for t in range(n - 1):
        side = int(signals.iloc[t])

        # Filter out FLAT sessions — meta-labeling evaluates ONLY trade candidates
        if side == 0:
            continue

        if side not in (-1, 1):
            continue

        t_signal = timestamps.iloc[t]
        sigma_t = float(daily_vol.iloc[t])

        if pd.isna(sigma_t):
            continue

        entry_idx = t + 1
        t_entry = timestamps.iloc[entry_idx]
        p_entry = float(df[open_col].iloc[entry_idx])

        # Side-conditioned barrier definitions
        pt_dist = p_entry * profit_multiplier * sigma_t
        sl_dist = p_entry * stop_multiplier * sigma_t

        if side == 1:  # LONG
            profit_barrier = p_entry + pt_dist
            stop_barrier = p_entry - sl_dist
        else:          # SHORT
            profit_barrier = p_entry - pt_dist
            stop_barrier = p_entry + sl_dist

        max_idx = entry_idx + vertical_horizon - 1
        if max_idx >= n:
            if require_full_horizon:
                continue
            max_idx = n - 1

        t_vertical = timestamps.iloc[max_idx]

        hit_type: str | None = None
        touch_idx: int = max_idx
        exit_price: float = float(df[price_col].iloc[max_idx])

        # Step through future path from entry_idx (t+1) to max_idx
        for j in range(entry_idx, max_idx + 1):
            bar_high = float(df[high_col].iloc[j])
            bar_low = float(df[low_col].iloc[j])
            bar_close = float(df[price_col].iloc[j])

            if side == 1:  # LONG
                hit_profit = bar_high >= profit_barrier
                hit_stop = bar_low <= stop_barrier
            else:          # SHORT
                hit_profit = bar_low <= profit_barrier
                hit_stop = bar_high >= stop_barrier

            if hit_profit and hit_stop:
                # Same-bar double breach
                if same_bar_policy == "exclude":
                    hit_type = "excluded"
                    break
                else:
                    hit_type = "ambiguous_stop"
                    touch_idx = j
                    exit_price = stop_barrier
                    break
            elif hit_profit:
                hit_type = "profit"
                touch_idx = j
                exit_price = profit_barrier
                break
            elif hit_stop:
                hit_type = "stop"
                touch_idx = j
                exit_price = stop_barrier
                break

        if hit_type == "excluded":
            continue

        # Handle vertical expiration
        if hit_type is None:
            hit_type = "vertical"
            touch_idx = max_idx
            exit_price = float(df[price_col].iloc[max_idx])

        # Map to binary meta-label (1 = Success, 0 = Failure)
        if hit_type == "profit":
            meta_label = 1
        elif hit_type in ("stop", "ambiguous_stop"):
            meta_label = 0
        elif hit_type == "vertical":
            if vertical_barrier_policy == "exclude":
                continue
            elif vertical_barrier_policy == "return_sign":
                # Directional return check
                if side == 1:
                    dir_ret = (exit_price - p_entry) / p_entry
                else:
                    dir_ret = (p_entry - exit_price) / p_entry
                meta_label = 1 if dir_ret > 0.0 else 0
            else:
                # Default 'failure' policy
                meta_label = 0
        else:
            meta_label = 0

        # Compute directional trade return
        if side == 1:
            ret_at_touch = (exit_price - p_entry) / p_entry
        else:
            ret_at_touch = (p_entry - exit_price) / p_entry

        t_end = timestamps.iloc[touch_idx]
        elapsed_bars = (touch_idx - entry_idx) + 1

        events.append(MetaLabelEvent(
            signal_timestamp=t_signal,
            signal_side=side,
            entry_timestamp=t_entry,
            entry_price=p_entry,
            profit_barrier=profit_barrier,
            stop_barrier=stop_barrier,
            vertical_barrier=t_vertical,
            event_start=t_entry,
            event_end=t_end,
            exit_price=exit_price,
            barrier_hit=hit_type,
            meta_label=meta_label,
            return_at_touch=ret_at_touch,
            horizon_bars=elapsed_bars,
        ))

    if not events:
        return pd.DataFrame(columns=[
            "signal_timestamp", "signal_side", "entry_timestamp", "entry_price",
            "profit_barrier", "stop_barrier", "vertical_barrier",
            "event_start", "event_end", "exit_price", "barrier_hit",
            "meta_label", "return_at_touch", "horizon_bars"
        ])

    return pd.DataFrame([e.__dict__ for e in events])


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
    Compute raw unconditioned directional Triple-Barrier labels across all sessions.
    Maintained for backward-compatible benchmark and regression tests.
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

    for t in range(n - 1):
        t_decision = timestamps.iloc[t]
        sigma_t = daily_vol.iloc[t]

        if pd.isna(sigma_t):
            continue

        entry_idx = t + 1
        t_entry = timestamps.iloc[entry_idx]
        p_entry = float(df[open_col].iloc[entry_idx])

        pt_dist = p_entry * profit_multiplier * float(sigma_t)
        sl_dist = p_entry * stop_multiplier * float(sigma_t)
        upper_barrier = p_entry + pt_dist
        lower_barrier = p_entry - sl_dist

        max_idx = entry_idx + vertical_horizon - 1
        if max_idx >= n:
            if require_full_horizon:
                continue
            max_idx = n - 1

        t_vertical = timestamps.iloc[max_idx]

        hit_type: str | None = None
        touch_idx: int = max_idx
        exit_price: float = float(df[price_col].iloc[max_idx])

        for j in range(entry_idx, max_idx + 1):
            bar_high = float(df[high_col].iloc[j])
            bar_low = float(df[low_col].iloc[j])
            bar_close = float(df[price_col].iloc[j])

            hit_upper = bar_high >= upper_barrier
            hit_lower = bar_low <= lower_barrier

            if hit_upper and hit_lower:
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
