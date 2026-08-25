"""
src.features.returns
====================
Deterministic return calculation engine for ES futures price series.

Implements:
  - 1-period Simple Return: R_t = C_t / C_{t-1} - 1
  - 1-period Log Return:    r_t = ln(C_t / C_{t-1})
  - Multi-period (k-period) Simple & Log Returns
  - Cumulative Returns

Mathematical Identity:
  r_t = ln(1 + R_t) <=> R_t = exp(r_t) - 1

Design Principles:
  - Pure deterministic functions; zero side effects.
  - Preserves index and datetime alignment.
  - Zero look-ahead bias (operates strictly on past and current values).
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def compute_simple_returns(
    prices: pd.Series | pd.DataFrame,
    periods: int = 1,
    fill_na: bool = False,
) -> pd.Series | pd.DataFrame:
    """
    Calculate simple percentage returns over a given period horizon.

    R_t(k) = (P_t - P_{t-k}) / P_{t-k} = P_t / P_{t-k} - 1

    Parameters
    ----------
    prices : pd.Series or pd.DataFrame
        Price series (e.g. daily Close). Must be strictly positive.
    periods : int, default 1
        Lookback lag horizon (k).
    fill_na : bool, default False
        Whether to fill initial NaN values with 0.0.

    Returns
    -------
    pd.Series or pd.DataFrame
        Simple return series.
    """
    if periods < 1:
        raise ValueError(f"Periods must be a positive integer >= 1, got {periods}")

    returns = prices.pct_change(periods=periods)
    if fill_na:
        returns = returns.fillna(0.0)
    return returns


def compute_log_returns(
    prices: pd.Series | pd.DataFrame,
    periods: int = 1,
    fill_na: bool = False,
) -> pd.Series | pd.DataFrame:
    """
    Calculate continuously compounded log returns over a given period horizon.

    r_t(k) = ln(P_t / P_{t-k}) = ln(P_t) - ln(P_{t-k})

    Parameters
    ----------
    prices : pd.Series or pd.DataFrame
        Price series (e.g. daily Close). Must be strictly positive.
    periods : int, default 1
        Lookback lag horizon (k).
    fill_na : bool, default False
        Whether to fill initial NaN values with 0.0.

    Returns
    -------
    pd.Series or pd.DataFrame
        Log return series.
    """
    if periods < 1:
        raise ValueError(f"Periods must be a positive integer >= 1, got {periods}")

    if (prices <= 0).any().any() if isinstance(prices, pd.DataFrame) else (prices <= 0).any():
        raise ValueError("Prices must be strictly positive (> 0) to compute log returns.")

    log_prices = np.log(prices)
    returns = log_prices.diff(periods=periods)
    if fill_na:
        returns = returns.fillna(0.0)
    return returns


def add_return_features(
    df: pd.DataFrame,
    price_col: str = "close",
    horizons: list[int] | tuple[int, ...] = (1, 5, 10, 20),
) -> pd.DataFrame:
    """
    Append 1-day and multi-horizon simple and log return columns to DataFrame.

    Generated Columns:
      - return_1d (simple 1-day return)
      - log_return_1d (log 1-day return)
      - return_{k}d (simple k-day return)
      - log_return_{k}d (log k-day return)

    Parameters
    ----------
    df : pd.DataFrame
        Input market dataset containing at minimum `price_col`.
    price_col : str, default 'close'
        Name of price column to base returns upon.
    horizons : list or tuple of int, default (1, 5, 10, 20)
        Horizon lags for multi-period returns.

    Returns
    -------
    pd.DataFrame
        Copy of DataFrame with return features appended.
    """
    if price_col not in df.columns:
        raise KeyError(f"Price column '{price_col}' not found in DataFrame.")

    out = df.copy()
    prices = out[price_col]

    for k in horizons:
        if k == 1:
            out["return_1d"] = compute_simple_returns(prices, periods=1)
            out["log_return_1d"] = compute_log_returns(prices, periods=1)
        else:
            out[f"return_{k}d"] = compute_simple_returns(prices, periods=k)
            out[f"log_return_{k}d"] = compute_log_returns(prices, periods=k)

    return out
