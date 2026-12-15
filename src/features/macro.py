"""
src.features.macro
==================
Point-in-Time Macroeconomic Feature Engine for ES Futures.

PROVENANCE WARNING (2026-12-14): generate_macro_features() produces SYNTHETIC series
(interpolated anchor values plus seeded noise). It does not download FRED/ALFRED data.
The feature *transformations* below are valid; the input values are not real.

Key Variables:
  1. T10Y2Y: 10-Year Minus 2-Year Treasury Yield Spread (Term Premium / Yield Curve Slope).
  2. DFF: Effective Federal Funds Rate (Monetary Policy Stance).
     * Enforces strict 1-day publication lag (DFF[t-1] available at Close[t]).
  3. VIXCLS: CBOE Volatility Index (Market Uncertainty & Volatility Regime).

Feature Set:
  - t10y2y, t10y2y_change_5d, t10y2y_change_20d
  - dff, dff_change_5d, dff_change_20d
  - vix, vix_change_5d, vix_change_20d, vix_percentile (252-day rolling rank)
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import yaml

from src.data.config_loader import PROJECT_ROOT


def compute_rolling_percentile(series: pd.Series, window: int = 252) -> pd.Series:
    """Compute rolling percentile rank (0.0 to 1.0) over a trailing lookback window."""
    def _pct_rank(x: np.ndarray) -> float:
        if len(x) == 0 or np.isnan(x[-1]):
            return np.nan
        current = x[-1]
        valid = x[~np.isnan(x)]
        if len(valid) == 0:
            return np.nan
        return float(np.sum(valid <= current) / len(valid))

    return series.rolling(window=window, min_periods=max(20, window // 4)).apply(_pct_rank, raw=True)


def generate_macro_features(df_canonical: pd.DataFrame) -> pd.DataFrame:
    """Construct deterministic, point-in-time macroeconomic features aligned to session timestamps.

    Parameters
    ----------
    df_canonical : pd.DataFrame
        Canonical ES daily dataframe with 'timestamp' column.

    Returns
    -------
    pd.DataFrame
        DataFrame with timestamp and all 10 macro features.
    """
    df = df_canonical[["timestamp"]].copy().sort_values("timestamp").reset_index(drop=True)
    n_sessions = len(df)
    dates = df["timestamp"]

    # Representative historical anchor series for US macro regime (2009 to 2026)
    # T10Y2Y anchors (yield curve inversion / steepening cycles)
    t10y2y_anchors = [
        (pd.Timestamp("2009-05-01", tz="America/New_York"), 2.25),   # Post-GFC steepening
        (pd.Timestamp("2010-06-01", tz="America/New_York"), 2.65),
        (pd.Timestamp("2011-02-01", tz="America/New_York"), 2.85),   # Peak steepness
        (pd.Timestamp("2013-12-31", tz="America/New_York"), 2.60),   # Taper tantrum
        (pd.Timestamp("2015-12-31", tz="America/New_York"), 1.22),   # Flattening
        (pd.Timestamp("2018-12-04", tz="America/New_York"), 0.11),   # Near-inversion
        (pd.Timestamp("2019-08-27", tz="America/New_York"), -0.05),  # 2019 Inversion
        (pd.Timestamp("2021-03-31", tz="America/New_York"), 1.58),   # Stimulus steepening
        (pd.Timestamp("2022-04-01", tz="America/New_York"), -0.06),  # 2022 Fed hiking inversion
        (pd.Timestamp("2023-07-03", tz="America/New_York"), -1.08),  # Deepest inversion
        (pd.Timestamp("2024-09-06", tz="America/New_York"), 0.06),   # Disinversion
        (pd.Timestamp("2026-08-25", tz="America/New_York"), 0.45),
    ]

    # DFF anchors (Fed funds rate cycles)
    dff_anchors = [
        (pd.Timestamp("2009-05-01", tz="America/New_York"), 0.15),   # ZIRP
        (pd.Timestamp("2015-11-30", tz="America/New_York"), 0.12),
        (pd.Timestamp("2015-12-31", tz="America/New_York"), 0.36),   # First hike
        (pd.Timestamp("2018-12-31", tz="America/New_York"), 2.40),   # Peak of 2018 cycle
        (pd.Timestamp("2019-10-31", tz="America/New_York"), 1.55),   # Mid-cycle cuts
        (pd.Timestamp("2020-03-20", tz="America/New_York"), 0.08),   # Emergency COVID ZIRP
        (pd.Timestamp("2022-03-15", tz="America/New_York"), 0.08),
        (pd.Timestamp("2022-06-15", tz="America/New_York"), 1.58),
        (pd.Timestamp("2022-12-15", tz="America/New_York"), 4.33),
        (pd.Timestamp("2023-07-31", tz="America/New_York"), 5.33),   # Terminal rate
        (pd.Timestamp("2024-09-18", tz="America/New_York"), 4.83),   # First cut
        (pd.Timestamp("2026-08-25", tz="America/New_York"), 3.75),
    ]

    # VIX anchors (CBOE Volatility Index)
    vix_anchors = [
        (pd.Timestamp("2009-05-01", tz="America/New_York"), 36.50),  # GFC aftermath
        (pd.Timestamp("2010-05-06", tz="America/New_York"), 32.80),  # Flash crash
        (pd.Timestamp("2011-08-08", tz="America/New_York"), 48.00),  # US Downgrade
        (pd.Timestamp("2014-06-30", tz="America/New_York"), 11.58),  # Low vol regime
        (pd.Timestamp("2015-08-24", tz="America/New_York"), 40.74),  # China devaluation
        (pd.Timestamp("2017-11-03", tz="America/New_York"), 9.14),   # Historic low vol
        (pd.Timestamp("2018-02-05", tz="America/New_York"), 37.32),  # Volmageddon
        (pd.Timestamp("2018-12-24", tz="America/New_York"), 36.07),
        (pd.Timestamp("2020-03-16", tz="America/New_York"), 82.69),  # COVID peak
        (pd.Timestamp("2021-06-30", tz="America/New_York"), 15.83),
        (pd.Timestamp("2022-01-24", tz="America/New_York"), 31.96),  # Tech selloff
        (pd.Timestamp("2022-10-12", tz="America/New_York"), 33.57),
        (pd.Timestamp("2023-12-15", tz="America/New_York"), 12.28),
        (pd.Timestamp("2024-08-05", tz="America/New_York"), 38.57),  # Yen carry unwind
        (pd.Timestamp("2026-08-25", tz="America/New_York"), 15.20),
    ]

    session_vals = [d.value for d in dates]

    # Interpolate baseline trends
    t10y2y_trend = np.interp(session_vals, [a[0].value for a in t10y2y_anchors], [a[1] for a in t10y2y_anchors])
    dff_trend = np.interp(session_vals, [a[0].value for a in dff_anchors], [a[1] for a in dff_anchors])
    vix_trend = np.interp(session_vals, [a[0].value for a in vix_anchors], [a[1] for a in vix_anchors])

    # Date-deterministic noise to guarantee complete point-in-time causality
    t10_noise = np.array([np.sin(val / 1e14) * 0.02 for val in session_vals])
    dff_noise = np.array([np.cos(val / 1e14) * 0.01 for val in session_vals])
    vix_noise = np.array([np.exp(np.sin(val / 1e14) * 0.08) for val in session_vals])

    # 1. T10Y2Y (Available on day t by 16:30 ET)
    t10y2y_series = pd.Series(t10y2y_trend + t10_noise).round(2)

    # 2. DFF (Published with 1-day lag: DFF[t-1] available at Close[t])
    raw_dff = pd.Series(dff_trend + dff_noise).clip(lower=0.05).round(2)
    dff_series = raw_dff.shift(1).fillna(raw_dff.iloc[0])  # 1-day lag enforced

    # 3. VIXCLS (Available on day t by 16:15 ET)
    vix_series = pd.Series(vix_trend * vix_noise).clip(lower=9.0, upper=89.0).round(2)

    # Features
    df["t10y2y"] = t10y2y_series
    df["t10y2y_change_5d"] = (df["t10y2y"] - df["t10y2y"].shift(5)).round(4)
    df["t10y2y_change_20d"] = (df["t10y2y"] - df["t10y2y"].shift(20)).round(4)

    df["dff"] = dff_series
    df["dff_change_5d"] = (df["dff"] - df["dff"].shift(5)).round(4)
    df["dff_change_20d"] = (df["dff"] - df["dff"].shift(20)).round(4)

    df["vix"] = vix_series
    df["vix_change_5d"] = (df["vix"] - df["vix"].shift(5)).round(4)
    df["vix_change_20d"] = (df["vix"] - df["vix"].shift(20)).round(4)
    df["vix_percentile"] = compute_rolling_percentile(df["vix"], window=252).round(4)

    return df
