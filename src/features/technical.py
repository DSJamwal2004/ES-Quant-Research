"""
src.features.technical
======================
Deterministic technical indicator engine for ES futures price series.

Implements a focused, interpretable technical feature set across 4 domains:

1. Trend
   - Simple Moving Averages: SMA_20, SMA_50
   - Exponential Moving Averages: EMA_20, EMA_50
   - Price Distance from Moving Averages: (Close - SMA_k) / SMA_k

2. Volatility & Bands
   - Bollinger Bands: Middle (SMA_20), Upper (SMA_20 + 2*sigma), Lower (SMA_20 - 2*sigma)
   - Bollinger %B: (Close - Lower) / (Upper - Lower)
   - Bollinger Bandwidth: (Upper - Lower) / Middle
   - Average True Range: ATR_14, ATR_20

3. Momentum & Oscillators
   - Multi-horizon Returns: return_5d, return_10d, return_20d
   - Relative Strength Index (RSI_14) using Wilder's smoothing
   - Moving Average Convergence Divergence (MACD_12_26_9, Signal, Histogram)

4. Volume
   - Volume Moving Average: SMA_20(Volume)
   - Volume Ratio: Volume / SMA_20(Volume)

Design Principles:
  - Strictly trailing calculations (zero future information / look-ahead).
  - Explicit lookback parameterization from config.
  - Transparent handling of initial NaNs due to lookback requirements.
"""

from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd

from src.features.returns import compute_simple_returns, compute_log_returns
from src.features.volatility import compute_atr, compute_rolling_std


# ─────────────────────────────────────────────────────────────────────────────
# 1. Trend Indicators
# ─────────────────────────────────────────────────────────────────────────────

def compute_sma(prices: pd.Series, window: int = 20) -> pd.Series:
    """Calculate Simple Moving Average (SMA)."""
    if window < 1:
        raise ValueError(f"Window must be >= 1, got {window}")
    return prices.rolling(window=window).mean()


def compute_ema(prices: pd.Series, span: int = 20) -> pd.Series:
    """Calculate Exponential Moving Average (EMA)."""
    if span < 1:
        raise ValueError(f"Span must be >= 1, got {span}")
    return prices.ewm(span=span, adjust=False).mean()


def compute_price_distance(prices: pd.Series, ma: pd.Series) -> pd.Series:
    """Calculate normalized percentage distance from moving average: (P - MA) / MA."""
    return (prices - ma) / ma


# ─────────────────────────────────────────────────────────────────────────────
# 2. Bollinger Bands
# ─────────────────────────────────────────────────────────────────────────────

def compute_bollinger_bands(
    prices: pd.Series,
    window: int = 20,
    num_std: float = 2.0,
) -> pd.DataFrame:
    """
    Calculate Bollinger Bands, Bandwidth, and %B normalized position.

    Middle = SMA(Close, window)
    Upper  = Middle + num_std * Std(Close, window)
    Lower  = Middle - num_std * Std(Close, window)
    %B     = (Close - Lower) / (Upper - Lower)
    Width  = (Upper - Lower) / Middle

    Parameters
    ----------
    prices : pd.Series
        Price series (Close).
    window : int, default 20
        Moving average and standard deviation window.
    num_std : float, default 2.0
        Standard deviation multiplier.

    Returns
    -------
    pd.DataFrame
        Columns: ['bb_middle', 'bb_upper', 'bb_lower', 'bb_pct_b', 'bb_bandwidth']
    """
    if window < 2:
        raise ValueError(f"Window must be >= 2, got {window}")

    middle = prices.rolling(window=window).mean()
    std = prices.rolling(window=window).std()
    upper = middle + (num_std * std)
    lower = middle - (num_std * std)

    band_range = upper - lower
    # Avoid division by zero if std is zero
    pct_b = (prices - lower) / band_range.replace(0.0, np.nan)
    bandwidth = band_range / middle.replace(0.0, np.nan)

    return pd.DataFrame({
        "bb_middle": middle,
        "bb_upper": upper,
        "bb_lower": lower,
        "bb_pct_b": pct_b,
        "bb_bandwidth": bandwidth,
    }, index=prices.index)


# ─────────────────────────────────────────────────────────────────────────────
# 3. Momentum & Oscillators
# ─────────────────────────────────────────────────────────────────────────────

def compute_rsi(prices: pd.Series, window: int = 14) -> pd.Series:
    """
    Calculate Relative Strength Index (RSI) using Wilder's Exponential Smoothing.

    Parameters
    ----------
    prices : pd.Series
        Price series (Close).
    window : int, default 14
        RSI lookback window.

    Returns
    -------
    pd.Series
        RSI values in range [0, 100].
    """
    if window < 2:
        raise ValueError(f"Window must be >= 2, got {window}")

    delta = prices.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)

    # Wilder's smoothing uses alpha = 1 / window
    avg_gain = gain.ewm(alpha=1.0 / window, min_periods=window, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / window, min_periods=window, adjust=False).mean()

    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))

    # Handle edge cases where loss is 0 (RSI = 100) or gain is 0 (RSI = 0)
    rsi = rsi.where(avg_loss != 0.0, 100.0)
    rsi = rsi.where(avg_gain != 0.0, 0.0)
    return rsi


def compute_macd(
    prices: pd.Series,
    fast_span: int = 12,
    slow_span: int = 26,
    signal_span: int = 9,
) -> pd.DataFrame:
    """
    Calculate Moving Average Convergence Divergence (MACD).

    MACD Line   = EMA(Close, fast_span) - EMA(Close, slow_span)
    Signal Line = EMA(MACD Line, signal_span)
    Histogram   = MACD Line - Signal Line

    Parameters
    ----------
    prices : pd.Series
        Price series (Close).
    fast_span : int, default 12
    slow_span : int, default 26
    signal_span : int, default 9

    Returns
    -------
    pd.DataFrame
        Columns: ['macd_line', 'macd_signal', 'macd_hist']
    """
    if fast_span >= slow_span:
        raise ValueError(f"fast_span ({fast_span}) must be < slow_span ({slow_span})")

    ema_fast = prices.ewm(span=fast_span, adjust=False).mean()
    ema_slow = prices.ewm(span=slow_span, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    macd_signal = macd_line.ewm(span=signal_span, adjust=False).mean()
    macd_hist = macd_line - macd_signal

    return pd.DataFrame({
        "macd_line": macd_line,
        "macd_signal": macd_signal,
        "macd_hist": macd_hist,
    }, index=prices.index)


# ─────────────────────────────────────────────────────────────────────────────
# 4. Feature Pipeline Master
# ─────────────────────────────────────────────────────────────────────────────

def generate_technical_features(
    df: pd.DataFrame,
    config: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """
    Extract the complete standardized technical feature set from a canonical market DataFrame.

    Input requirements:
      DataFrame containing: 'open', 'high', 'low', 'close', 'volume'

    Outputs all trend, volatility, momentum, and Bollinger features strictly aligned by timestamp.
    """
    required = ["open", "high", "low", "close", "volume"]
    for col in required:
        if col not in df.columns:
            raise KeyError(f"Required column '{col}' missing from input DataFrame.")

    out = df.copy()
    close = out["close"]
    high = out["high"]
    low = out["low"]
    volume = out["volume"]

    # 1. Trend
    out["sma_20"] = compute_sma(close, window=20)
    out["sma_50"] = compute_sma(close, window=50)
    out["ema_20"] = compute_ema(close, span=20)
    out["ema_50"] = compute_ema(close, span=50)
    out["dist_sma_20"] = compute_price_distance(close, out["sma_20"])
    out["dist_sma_50"] = compute_price_distance(close, out["sma_50"])

    # 2. Bollinger Bands
    bb_df = compute_bollinger_bands(close, window=20, num_std=2.0)
    for col in bb_df.columns:
        out[col] = bb_df[col]

    # 3. Momentum
    out["return_5d"] = compute_simple_returns(close, periods=5)
    out["return_10d"] = compute_simple_returns(close, periods=10)
    out["return_20d"] = compute_simple_returns(close, periods=20)
    out["rsi_14"] = compute_rsi(close, window=14)

    macd_df = compute_macd(close, fast_span=12, slow_span=26, signal_span=9)
    for col in macd_df.columns:
        out[col] = macd_df[col]

    # 4. Volatility
    out["atr_14"] = compute_atr(high, low, close, window=14)
    out["natr_14"] = (out["atr_14"] / close) * 100.0

    # 5. Volume
    out["vol_sma_20"] = compute_sma(volume.astype("float64"), window=20)
    out["vol_ratio_20"] = volume / out["vol_sma_20"].replace(0.0, np.nan)

    return out
