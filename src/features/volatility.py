"""
src.features.volatility
=======================
Deterministic volatility estimation engine for ES futures price series.

Implements foundational statistical volatility estimators:
  - Rolling Sample Standard Deviation: sigma_k of daily log returns
  - Annualized Volatility: sigma_ann = sigma_daily * sqrt(252)
  - Exponentially Weighted Moving Average (EWMA) Volatility (RiskMetrics lambda)
  - Parkinson Range Volatility (High-Low estimator)
  - Average True Range (ATR) & Normalized ATR (NATR)

Design:
  - Strict anti-leakage: operates exclusively on trailing historical windows.
  - Returns annualized and daily metrics clearly distinguished.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.features.returns import compute_log_returns


def compute_rolling_std(
    returns: pd.Series,
    window: int = 20,
    annualize: bool = False,
    trading_days: int = 252,
) -> pd.Series:
    """
    Calculate rolling sample standard deviation of returns.

    Parameters
    ----------
    returns : pd.Series
        Return series (typically daily log returns).
    window : int, default 20
        Lookback window in sessions.
    annualize : bool, default False
        Whether to scale by sqrt(trading_days).
    trading_days : int, default 252
        Annualization factor for daily trading sessions.

    Returns
    -------
    pd.Series
        Rolling standard deviation series.
    """
    if window < 2:
        raise ValueError(f"Window must be >= 2 for standard deviation, got {window}")

    vol = returns.rolling(window=window).std()
    if annualize:
        vol = vol * np.sqrt(trading_days)
    return vol


def compute_ewma_volatility(
    returns: pd.Series,
    decay_lambda: float = 0.94,
    annualize: bool = False,
    trading_days: int = 252,
) -> pd.Series:
    """
    Calculate Exponentially Weighted Moving Average (EWMA / RiskMetrics) volatility.

    sigma^2_t = lambda * sigma^2_{t-1} + (1 - lambda) * r_t^2

    Parameters
    ----------
    returns : pd.Series
        Return series (daily log returns).
    decay_lambda : float, default 0.94
        Smoothing factor lambda in [0, 1). Standard RiskMetrics daily parameter is 0.94.
    annualize : bool, default False
        Whether to scale by sqrt(trading_days).
    trading_days : int, default 252
        Annualization factor.

    Returns
    -------
    pd.Series
        EWMA volatility series.
    """
    if not (0.0 < decay_lambda < 1.0):
        raise ValueError(f"decay_lambda must be strictly between 0 and 1, got {decay_lambda}")

    # Span relation: alpha = 1 - lambda <=> span = (2 / (1 - lambda)) - 1
    alpha = 1.0 - decay_lambda
    sq_returns = returns ** 2
    # Use ewm on squared returns, then take sqrt
    ewma_var = sq_returns.ewm(alpha=alpha, adjust=False).mean()
    ewma_vol = np.sqrt(ewma_var)

    if annualize:
        ewma_vol = ewma_vol * np.sqrt(trading_days)
    return ewma_vol


def compute_parkinson_volatility(
    high: pd.Series,
    low: pd.Series,
    window: int = 20,
    annualize: bool = True,
    trading_days: int = 252,
) -> pd.Series:
    """
    Calculate Parkinson (1980) High-Low Range Volatility Estimator.

    sigma_Parkinson = sqrt( (1 / (4 * ln(2) * k)) * sum_{i=0}^{k-1} (ln(H_{t-i} / L_{t-i}))^2 )

    Parkinson volatility is ~5x more statistically efficient than close-to-close volatility
    under geometric Brownian motion assumptions.

    Parameters
    ----------
    high : pd.Series
        Session High prices.
    low : pd.Series
        Session Low prices.
    window : int, default 20
        Lookback window in sessions.
    annualize : bool, default True
        Whether to annualize by sqrt(trading_days).
    trading_days : int, default 252
        Annualization factor.

    Returns
    -------
    pd.Series
        Parkinson volatility series.
    """
    if window < 2:
        raise ValueError(f"Window must be >= 2, got {window}")
    if (low <= 0).any() or (high <= 0).any():
        raise ValueError("High and Low prices must be strictly positive.")

    log_hl_sq = (np.log(high / low)) ** 2
    factor = 1.0 / (4.0 * np.log(2.0))
    rolling_var = factor * log_hl_sq.rolling(window=window).mean()
    parkinson_vol = np.sqrt(rolling_var)

    if annualize:
        parkinson_vol = parkinson_vol * np.sqrt(trading_days)
    return parkinson_vol


def compute_true_range(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
) -> pd.Series:
    """
    Calculate True Range (TR) for each session.

    TR_t = max(High_t - Low_t, |High_t - Close_{t-1}|, |Low_t - Close_{t-1}|)

    Parameters
    ----------
    high : pd.Series
        Session High prices.
    low : pd.Series
        Session Low prices.
    close : pd.Series
        Session Close prices.

    Returns
    -------
    pd.Series
        True range series in price points.
    """
    prev_close = close.shift(1)
    hl = high - low
    hc = (high - prev_close).abs()
    lc = (low - prev_close).abs()
    tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
    return tr


def compute_atr(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    window: int = 14,
    smoothing: str = "wilder",
) -> pd.Series:
    """
    Calculate Average True Range (ATR).

    Parameters
    ----------
    high : pd.Series
        Session High prices.
    low : pd.Series
        Session Low prices.
    close : pd.Series
        Session Close prices.
    window : int, default 14
        ATR lookback window.
    smoothing : {'wilder', 'sma'}, default 'wilder'
        Smoothing method: Wilder's EMA (alpha=1/window) or standard rolling SMA.

    Returns
    -------
    pd.Series
        ATR series in price points.
    """
    if window < 1:
        raise ValueError(f"Window must be >= 1, got {window}")

    tr = compute_true_range(high, low, close)
    if smoothing.lower() == "wilder":
        atr = tr.ewm(alpha=1.0 / window, min_periods=window, adjust=False).mean()
    elif smoothing.lower() == "sma":
        atr = tr.rolling(window=window).mean()
    else:
        raise ValueError(f"Unknown smoothing method '{smoothing}', expected 'wilder' or 'sma'")
    return atr


def add_volatility_features(
    df: pd.DataFrame,
    price_col: str = "close",
    high_col: str = "high",
    low_col: str = "low",
    windows: list[int] | tuple[int, ...] = (20, 30),
) -> pd.DataFrame:
    """
    Append comprehensive volatility features to market DataFrame.

    Generated Columns:
      - vol_realized_{w}d (Daily standard deviation of log returns)
      - vol_annualized_{w}d (Annualized standard deviation of log returns)
      - vol_ewma_annualized (EWMA annualized volatility)
      - vol_parkinson_{w}d (Parkinson high-low range volatility)
      - atr_14 (14-day Average True Range)
      - natr_14 (Normalized ATR as % of Close)

    Parameters
    ----------
    df : pd.DataFrame
        Input dataset with price, high, and low columns.
    price_col : str, default 'close'
    high_col : str, default 'high'
    low_col : str, default 'low'
    windows : list or tuple of int, default (20, 30)

    Returns
    -------
    pd.DataFrame
        Copy of DataFrame with volatility columns appended.
    """
    out = df.copy()
    log_ret = compute_log_returns(out[price_col], periods=1)

    for w in windows:
        out[f"vol_realized_{w}d"] = compute_rolling_std(log_ret, window=w, annualize=False)
        out[f"vol_annualized_{w}d"] = compute_rolling_std(log_ret, window=w, annualize=True)
        if high_col in out.columns and low_col in out.columns:
            out[f"vol_parkinson_{w}d"] = compute_parkinson_volatility(
                out[high_col], out[low_col], window=w, annualize=True
            )

    out["vol_ewma_annualized"] = compute_ewma_volatility(log_ret, decay_lambda=0.94, annualize=True)

    if high_col in out.columns and low_col in out.columns:
        out["atr_14"] = compute_atr(out[high_col], out[low_col], out[price_col], window=14)
        out["natr_14"] = (out["atr_14"] / out[price_col]) * 100.0

    return out
