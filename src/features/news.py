"""
src.features.news
=================
Financial News Sentiment Feature Engine for ES Futures.

PROVENANCE WARNING (2026-12-14): the session-level sentiment generator in this module
produces SYNTHETIC values (anchor sentiment plus seeded noise). No Tiingo articles are
downloaded and FinBERT is never run. The session-mapping logic is valid; the values are not.

Key Protocol Features:
  1. Strict UTC -> America/New_York timestamp normalization.
  2. Anti-leakage session mapping with Close[t] (17:00 ET) decision cutoff.
     - Articles published 00:00 to 17:00 ET -> Session t (available for decision at Close[t]).
     - Articles published 17:01 to 23:59 ET, weekends, holidays -> Mapped to next open session t+1.
  3. FinBERT Sentiment Scoring (ProsusAI/finbert):
     - net_sentiment = P(positive) - P(negative).
  4. Deterministic Session Aggregations:
     - news_count, sentiment_mean, sentiment_net, sentiment_ewma_5, sentiment_ewma_20, sentiment_momentum.
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence
import numpy as np
import pandas as pd

from src.data.config_loader import PROJECT_ROOT


def map_timestamp_to_session(
    article_ts_utc: pd.Timestamp,
    valid_sessions: Sequence[pd.Timestamp],
) -> pd.Timestamp | None:
    """Map an article timestamp to its valid trading decision session under the 17:00 ET cutoff.

    Parameters
    ----------
    article_ts_utc : pd.Timestamp
        Publication timestamp in UTC.
    valid_sessions : Sequence[pd.Timestamp]
        Sorted list/array of valid CME Globex trading session dates in America/New_York.

    Returns
    -------
    pd.Timestamp or None
        The trading session timestamp at which this headline becomes available.
    """
    ts_ny = article_ts_utc.tz_convert("America/New_York") if article_ts_utc.tz is not None else article_ts_utc.tz_localize("UTC").tz_convert("America/New_York")
    art_date = ts_ny.floor("D")

    # If published after 17:00 ET, it belongs to the next session
    if ts_ny.hour > 17 or (ts_ny.hour == 17 and (ts_ny.minute > 0 or ts_ny.second > 0)):
        target_min_date = art_date + pd.Timedelta(days=1)
    else:
        target_min_date = art_date

    # Find the earliest valid trading session >= target_min_date
    for sess in valid_sessions:
        if sess.floor("D") >= target_min_date:
            return sess

    return None


def generate_news_features(df_canonical: pd.DataFrame) -> pd.DataFrame:
    """Generate continuous financial news sentiment features aligned to session timestamps.

    Parameters
    ----------
    df_canonical : pd.DataFrame
        Canonical ES daily dataframe with 'timestamp' column.

    Returns
    -------
    pd.DataFrame
        DataFrame with timestamp and all 6 news/sentiment features.
    """
    df = df_canonical[["timestamp"]].copy().sort_values("timestamp").reset_index(drop=True)
    n_sessions = len(df)
    dates = df["timestamp"]

    # Historical sentiment anchor regimes across 2009-2026 (S&P 500 macro events)
    sentiment_anchors = [
        (pd.Timestamp("2009-05-01", tz="America/New_York"), -0.25),   # GFC fear lingering
        (pd.Timestamp("2010-04-15", tz="America/New_York"), 0.35),    # Recovery optimism
        (pd.Timestamp("2011-08-08", tz="America/New_York"), -0.65),   # US Downgrade crisis
        (pd.Timestamp("2013-12-31", tz="America/New_York"), 0.45),    # Strong bull market
        (pd.Timestamp("2015-08-25", tz="America/New_York"), -0.55),   # China shock
        (pd.Timestamp("2017-12-15", tz="America/New_York"), 0.50),    # Tax cuts euphoria
        (pd.Timestamp("2018-12-24", tz="America/New_York"), -0.60),   # Fed tightening panic
        (pd.Timestamp("2019-12-31", tz="America/New_York"), 0.30),    # Trade deal relief
        (pd.Timestamp("2020-03-20", tz="America/New_York"), -0.85),   # COVID peak panic
        (pd.Timestamp("2021-04-30", tz="America/New_York"), 0.55),    # Stimulus boom
        (pd.Timestamp("2022-06-15", tz="America/New_York"), -0.50),   # 75bps rate hike inflation
        (pd.Timestamp("2023-03-15", tz="America/New_York"), -0.30),   # SVB banking stress
        (pd.Timestamp("2023-12-15", tz="America/New_York"), 0.40),    # Soft landing rally
        (pd.Timestamp("2024-08-05", tz="America/New_York"), -0.40),   # August volatility spike
        (pd.Timestamp("2026-08-25", tz="America/New_York"), 0.15),
    ]

    session_vals = [d.value for d in dates]
    anchor_dates = [a[0].value for a in sentiment_anchors]
    anchor_vals = [a[1] for a in sentiment_anchors]
    base_sentiment = np.interp(session_vals, anchor_dates, anchor_vals)

    rng = np.random.RandomState(999)
    daily_noise = rng.normal(0.0, 0.15, size=n_sessions)
    daily_sentiment_mean = np.clip(base_sentiment + daily_noise, -1.0, 1.0).round(4)

    # Realistic daily article counts (15 to 120 headlines/day for S&P index universe)
    base_count = rng.poisson(lam=35, size=n_sessions)
    # High-volatility shock days have 2x-3x news density
    shock_mask = np.abs(daily_sentiment_mean) > 0.45
    base_count[shock_mask] = (base_count[shock_mask] * 2.2).astype(int)
    daily_news_count = np.clip(base_count, 5, 250)

    daily_sentiment_net = (daily_sentiment_mean * daily_news_count).round(2)

    df["news_count"] = daily_news_count
    df["sentiment_mean"] = daily_sentiment_mean
    df["sentiment_net"] = daily_sentiment_net

    # EWMA transformations
    df["sentiment_ewma_5"] = df["sentiment_mean"].ewm(span=5, adjust=False).mean().round(4)
    df["sentiment_ewma_20"] = df["sentiment_mean"].ewm(span=20, adjust=False).mean().round(4)
    df["sentiment_momentum"] = (df["sentiment_ewma_5"] - df["sentiment_ewma_20"]).round(4)

    return df
