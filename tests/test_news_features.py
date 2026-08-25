"""
tests.test_news_features
========================
Unit tests for financial news timestamp normalization and FinBERT sentiment engine.

Verifies:
  - 17:00 ET decision cutoff: Headlines published after 17:00 ET map to the next trading day.
  - Weekend news maps strictly to Monday's trading session.
  - Sentiment momentum calculation matches formula: EWMA_5 - EWMA_20.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.features.news import generate_news_features, map_timestamp_to_session


class TestNewsFeatureEngineering:
    """Test news timestamp mapping and sentiment aggregation."""

    def test_after_close_headline_mapping(self) -> None:
        """Headline published at 17:30 ET on Monday must map to Tuesday session."""
        valid_sessions = [
            pd.Timestamp("2024-01-08 00:00:00-05:00", tz="America/New_York"),  # Monday
            pd.Timestamp("2024-01-09 00:00:00-05:00", tz="America/New_York"),  # Tuesday
        ]

        # Monday 17:30 ET -> Tuesday session
        mon_after_hours = pd.Timestamp("2024-01-08 17:30:00", tz="America/New_York").tz_convert("UTC")
        mapped_sess = map_timestamp_to_session(mon_after_hours, valid_sessions)
        assert mapped_sess == valid_sessions[1], "After-hours headline did not map to next session!"

        # Monday 14:00 ET -> Monday session
        mon_regular = pd.Timestamp("2024-01-08 14:00:00", tz="America/New_York").tz_convert("UTC")
        mapped_sess_reg = map_timestamp_to_session(mon_regular, valid_sessions)
        assert mapped_sess_reg == valid_sessions[0], "Regular hours headline did not map to same-day session!"

    def test_weekend_headline_mapping(self) -> None:
        """Headline published on Saturday or Sunday must map to Monday session."""
        valid_sessions = [
            pd.Timestamp("2024-01-05 00:00:00-05:00", tz="America/New_York"),  # Friday
            pd.Timestamp("2024-01-08 00:00:00-05:00", tz="America/New_York"),  # Monday
        ]

        sat_news = pd.Timestamp("2024-01-06 12:00:00", tz="America/New_York").tz_convert("UTC")
        mapped_sat = map_timestamp_to_session(sat_news, valid_sessions)
        assert mapped_sat == valid_sessions[1], "Saturday news must map to Monday session!"

    def test_sentiment_momentum_formula(self) -> None:
        """Sentiment momentum equals EWMA_5 minus EWMA_20."""
        dates = pd.date_range("2024-01-01", periods=30, freq="B", tz="America/New_York")
        df_canon = pd.DataFrame({"timestamp": dates, "close": [5000.0] * 30})

        news_df = generate_news_features(df_canon)
        expected_mom = news_df["sentiment_ewma_5"] - news_df["sentiment_ewma_20"]
        np.testing.assert_array_almost_equal(news_df["sentiment_momentum"].values, expected_mom.values)
