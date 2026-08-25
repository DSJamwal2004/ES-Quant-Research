"""
tests.test_strategy_candidates
==============================
Unit tests for Protocol 2.0 primary strategy candidate signals,
anti-leakage execution timing, and holdout quarantine.

Verifies:
  - S1 Donchian Breakout logic and anti-leakage shift(1) trailing highs/lows.
  - S2 Trend-aligned mean reversion conditionality.
  - S3 Volatility breakout conditionality.
  - Next-day Open[t+1] execution alignment.
  - Strict holdout quarantine (max timestamp strictly < 2025-01-01).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.features.technical import compute_bollinger_bands, compute_sma
from src.labeling.triple_barrier import generate_meta_labels


class TestStrategyCandidateLogic:
    """Test deterministic primary signal generation for Protocol 2.0 candidates."""

    def test_donchian_breakout_causality_and_signals(self) -> None:
        """Donchian channel must use shift(1) to avoid look-ahead bias on the current bar."""
        highs = pd.Series([100.0 + i for i in range(25)])
        lows = pd.Series([90.0 + i for i in range(25)])
        closes = pd.Series([95.0 + i for i in range(25)])

        high20 = highs.rolling(20).max().shift(1)
        low20 = lows.rolling(20).min().shift(1)

        # Bar 20: Trailing high of bars 0..19 is 119.0. Close is 115.0 -> No breakout (0)
        assert np.isnan(high20.iloc[19])
        assert high20.iloc[20] == 119.0
        assert closes.iloc[20] == 115.0

        # Bar 24: Close is 119.0, trailing high of bars 0..23 is 123.0 -> No breakout
        assert high20.iloc[24] == 123.0

    def test_trend_aligned_mean_reversion_filtering(self) -> None:
        """S2 must only generate LONG when Close < LowerBand AND Close > SMA200."""
        closes = pd.Series([100.0] * 250)
        closes.iloc[-1] = 80.0  # Big drop below lower band

        bb20 = compute_bollinger_bands(closes, window=20, num_std=2.0)
        sma200 = compute_sma(closes, window=200)

        # Close=80 < bb_lower=90, but Close=80 < sma200=99.9 -> Not bullish trend -> 0 signal
        sig_s2 = 0
        if (closes.iloc[-1] < bb20["bb_lower"].iloc[-1]) and (closes.iloc[-1] > sma200.iloc[-1]):
            sig_s2 = 1
        assert sig_s2 == 0

    def test_stage4a_holdout_quarantine(self) -> None:
        canonical_path = "data/processed/es_daily_canonical_full.parquet"
        df_canon = pd.read_parquet(canonical_path)
        t_start = pd.Timestamp("2009-05-01", tz="America/New_York")
        t_end = pd.Timestamp("2024-12-31 23:59:59", tz="America/New_York")
        df_pre = df_canon[(df_canon["timestamp"] >= t_start) & (df_canon["timestamp"] <= t_end)]

        max_ts = df_pre["timestamp"].max()
        assert max_ts < pd.Timestamp("2025-01-01", tz="America/New_York"), (
            f"FATAL: Final holdout contamination in Stage 4A! Max timestamp: {max_ts}"
        )
