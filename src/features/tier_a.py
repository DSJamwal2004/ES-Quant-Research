"""
src.features.tier_a
===================
Authoritative Module for Protocol 2.0 Frozen 13 Tier-A Technical Features.

Tier-A Feature Catalog:
-----------------------
1.  `return_1d`           : 1-day simple price return (Close[t] / Close[t-1] - 1)
2.  `return_5d`           : 5-day price momentum (Close[t] / Close[t-5] - 1)
3.  `return_20d`          : 20-day price momentum (Close[t] / Close[t-20] - 1)
4.  `dist_sma_20`         : Normalized percentage distance from 20-day SMA ((Close - SMA_20) / SMA_20)
5.  `dist_sma_50`         : Normalized percentage distance from 50-day SMA ((Close - SMA_50) / SMA_50)
6.  `bb_pct_b`            : Normalized position within Bollinger envelope ((Close - Lower) / (Upper - Lower))
7.  `bb_bandwidth`        : Bollinger bandwidth squeeze ((Upper - Lower) / Middle)
8.  `rsi_14`              : 14-day Wilder smoothed Relative Strength Index
9.  `macd_hist`           : MACD momentum histogram (MACD_12_26 - Signal_9)
10. `vol_realized_20d`    : 20-day rolling sample standard deviation of daily log returns
11. `vol_ewma_annualized` : RiskMetrics EWMA annualized volatility (lambda=0.94)
12. `natr_14`             : Normalized Average True Range (ATR_14 / Close * 100)
13. `vol_ratio_20`        : Volume participation ratio (Volume / SMA_20(Volume))
"""

from __future__ import annotations

from typing import Sequence
import numpy as np
import pandas as pd

from src.features.returns import compute_simple_returns, compute_log_returns
from src.features.technical import (
    compute_sma,
    compute_price_distance,
    compute_bollinger_bands,
    compute_rsi,
    compute_macd,
)
from src.features.volatility import (
    compute_rolling_std,
    compute_ewma_volatility,
    compute_atr,
)

TIER_A_FEATURE_NAMES: list[str] = [
    "return_1d",
    "return_5d",
    "return_20d",
    "dist_sma_20",
    "dist_sma_50",
    "bb_pct_b",
    "bb_bandwidth",
    "rsi_14",
    "macd_hist",
    "vol_realized_20d",
    "vol_ewma_annualized",
    "natr_14",
    "vol_ratio_20",
]


def get_tier_a_feature_names() -> list[str]:
    """Return the frozen list of 13 Tier-A core technical feature names."""
    return list(TIER_A_FEATURE_NAMES)


def compute_tier_a_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute all 13 frozen Tier-A core technical features from raw OHLCV DataFrame.

    Parameters
    ----------
    df : pd.DataFrame
        Market DataFrame containing 'open', 'high', 'low', 'close', and 'volume'.

    Returns
    -------
    pd.DataFrame
        DataFrame containing exactly the 13 Tier-A feature columns.
    """
    required = ["open", "high", "low", "close", "volume"]
    for col in required:
        if col not in df.columns:
            raise KeyError(f"Required OHLCV column '{col}' missing from input DataFrame.")

    close = df["close"]
    high = df["high"]
    low = df["low"]
    volume = df["volume"]

    # 1. Returns & Momentum
    ret_1d = compute_simple_returns(close, periods=1)
    ret_5d = compute_simple_returns(close, periods=5)
    ret_20d = compute_simple_returns(close, periods=20)

    # 2. Trend Distances
    sma_20 = compute_sma(close, window=20)
    dist_sma_20 = compute_price_distance(close, sma_20)

    sma_50 = compute_sma(close, window=50)
    dist_sma_50 = compute_price_distance(close, sma_50)

    # 3. Bollinger Bands & %B
    bb_df = compute_bollinger_bands(close, window=20, num_std=2.0)
    bb_pct_b = bb_df["bb_pct_b"]
    bb_bandwidth = bb_df["bb_bandwidth"]

    # 4. Oscillators & Momentum Acceleration
    rsi_14 = compute_rsi(close, window=14)
    macd_df = compute_macd(close, fast_span=12, slow_span=26, signal_span=9)
    macd_hist = macd_df["macd_hist"]

    # 5. Volatility
    log_rets = compute_log_returns(close, periods=1)
    vol_realized_20d = compute_rolling_std(log_rets, window=20)
    vol_ewma_ann = compute_ewma_volatility(log_rets, decay_lambda=0.94, annualize=True)
    atr_14 = compute_atr(high, low, close, window=14)
    natr_14 = (atr_14 / close) * 100.0

    # 6. Volume
    vol_sma_20 = compute_sma(volume, window=20)
    vol_ratio_20 = volume / vol_sma_20.replace(0, np.nan)

    out = pd.DataFrame(
        {
            "return_1d": ret_1d,
            "return_5d": ret_5d,
            "return_20d": ret_20d,
            "dist_sma_20": dist_sma_20,
            "dist_sma_50": dist_sma_50,
            "bb_pct_b": bb_pct_b,
            "bb_bandwidth": bb_bandwidth,
            "rsi_14": rsi_14,
            "macd_hist": macd_hist,
            "vol_realized_20d": vol_realized_20d,
            "vol_ewma_annualized": vol_ewma_ann,
            "natr_14": natr_14,
            "vol_ratio_20": vol_ratio_20,
        },
        index=df.index,
    )

    return out


def extract_tier_a_features(df_features: pd.DataFrame) -> pd.DataFrame:
    """
    Extract the 13 Tier-A columns from an existing feature matrix DataFrame.

    Parameters
    ----------
    df_features : pd.DataFrame
        DataFrame containing at least the 13 Tier-A feature columns.

    Returns
    -------
    pd.DataFrame
        Subset DataFrame containing only the 13 Tier-A features.
    """
    for col in TIER_A_FEATURE_NAMES:
        if col not in df_features.columns:
            raise KeyError(f"Tier-A column '{col}' missing from feature DataFrame.")
    return df_features[TIER_A_FEATURE_NAMES].copy()
