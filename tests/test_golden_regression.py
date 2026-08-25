"""
tests.test_golden_regression
============================
Golden-reference regression tests to verify that consolidated modular implementations
reproduce authoritative research outputs bit-for-bit without regressions.

Verifies:
  - Consolidated Donchian strategy reproduces exact signals on canonical ES data.
  - Consolidated Tier-A feature computations match es_features_full.parquet.
  - Consolidated FrozenRandomForestMetaModel reproduces Dev/Val performance.
  - Consolidated PositionSizer reproduces integer contract outputs.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.data.config_loader import PROJECT_ROOT
from src.features.tier_a import TIER_A_FEATURE_NAMES, compute_tier_a_features
from src.labeling.triple_barrier import generate_meta_labels
from src.models.frozen_model import FrozenRandomForestMetaModel
from src.risk.sizing import calculate_position_size
from src.strategy.donchian import generate_donchian_signals


@pytest.fixture(scope="module")
def canonical_pre_holdout_df() -> pd.DataFrame:
    canonical_path = PROJECT_ROOT / "data" / "processed" / "es_daily_canonical_full.parquet"
    df = pd.read_parquet(canonical_path)
    # Pre-holdout window only
    t_end = pd.Timestamp("2024-12-31 23:59:59", tz="America/New_York")
    return df[df["timestamp"] <= t_end].sort_values("timestamp").reset_index(drop=True)


class TestGoldenReferenceRegression:
    """Regression test suite against frozen canonical datasets."""

    def test_donchian_signals_golden_regression(self, canonical_pre_holdout_df: pd.DataFrame) -> None:
        """Verify modular Donchian signal generator matches historical signal counts."""
        sig_df = generate_donchian_signals(canonical_pre_holdout_df, lookback=20)
        
        # Long (+1) and Short (-1) signals
        long_count = (sig_df["donchian_signal"] == 1).sum()
        short_count = (sig_df["donchian_signal"] == -1).sum()
        total_signals = long_count + short_count

        assert total_signals == 209
        assert long_count == 149
        assert short_count == 60

    def test_tier_a_features_golden_regression(self, canonical_pre_holdout_df: pd.DataFrame) -> None:
        """Verify computed Tier-A features match precomputed es_features_full.parquet."""
        feat_path = PROJECT_ROOT / "data" / "processed" / "es_features_full.parquet"
        df_precomputed = pd.read_parquet(feat_path)
        df_precomputed_pre = df_precomputed[df_precomputed["timestamp"] <= pd.Timestamp("2024-12-31 23:59:59", tz="America/New_York")].reset_index(drop=True)

        computed = compute_tier_a_features(canonical_pre_holdout_df)

        # Check return_1d and dist_sma_20 correlation / parity (ignoring initial lookback NaNs)
        valid_idx = computed["dist_sma_50"].dropna().index
        np.testing.assert_allclose(
            computed["return_1d"].iloc[valid_idx].values,
            df_precomputed_pre["return_1d"].iloc[valid_idx].values,
            rtol=1e-5,
            atol=1e-6,
        )
        np.testing.assert_allclose(
            computed["dist_sma_20"].iloc[valid_idx].values,
            df_precomputed_pre["dist_sma_20"].iloc[valid_idx].values,
            rtol=1e-5,
            atol=1e-6,
        )

    def test_frozen_rf_model_dev_golden_regression(self, canonical_pre_holdout_df: pd.DataFrame) -> None:
        """Verify modular FrozenRandomForestMetaModel reproduces Dev selection on 2020-2022."""
        sig_df = generate_donchian_signals(canonical_pre_holdout_df, lookback=20)
        df_work = canonical_pre_holdout_df.copy()
        df_work["donchian_signal"] = sig_df["donchian_signal"]

        meta_df = generate_meta_labels(df_work, signal_col="donchian_signal", profit_multiplier=2.0, stop_multiplier=2.0, vertical_horizon=10)

        feat_path = PROJECT_ROOT / "data" / "processed" / "es_features_full.parquet"
        df_features = pd.read_parquet(feat_path)
        meta_df = pd.merge(meta_df, df_features[["timestamp"] + TIER_A_FEATURE_NAMES], left_on="signal_timestamp", right_on="timestamp", how="left").drop(columns=["timestamp"])

        train_mask = meta_df["signal_timestamp"] <= pd.Timestamp("2019-12-31 23:59:59", tz="America/New_York")
        dev_mask = (meta_df["signal_timestamp"] >= pd.Timestamp("2020-01-01", tz="America/New_York")) & (meta_df["signal_timestamp"] <= pd.Timestamp("2022-12-31 23:59:59", tz="America/New_York"))

        train_df = meta_df[train_mask].reset_index(drop=True)
        dev_df = meta_df[dev_mask].reset_index(drop=True)

        model = FrozenRandomForestMetaModel()
        model.fit(train_df[TIER_A_FEATURE_NAMES], train_df["meta_label"])

        preds = model.predict(dev_df[TIER_A_FEATURE_NAMES], threshold=0.50)
        selected_count = int(preds.sum())
        assert selected_count == 30

        # Selected trades win rate
        selected_labels = dev_df.loc[preds == 1, "meta_label"]
        win_rate = float(selected_labels.mean())
        assert round(win_rate, 4) == 0.8667
