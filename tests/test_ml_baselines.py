"""
tests.test_ml_baselines
=======================
Unit and integration tests for ML baseline models, feature extraction,
and backtesting economic engine.

Verifies:
  - load_ml_dataset extracts strictly the 13 Tier-A features.
  - Final holdout dates (2025-01-01 to 2026-08-25) are strictly excluded from pre-final loading.
  - Logistic Regression, Random Forest, and XGBoost fit and produce valid probabilities [0, 1].
  - ML metrics and Economic backtesting metrics calculate accurately.
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from src.backtesting.engine import BASE_FRICTION, CONSERVATIVE_FRICTION, compute_performance_metrics
from src.models.baselines import (
    compute_ml_metrics,
    create_logistic_regression,
    create_random_forest,
    create_xgboost,
    get_tier_a_feature_names,
    load_ml_dataset,
)


class TestMLDatasetExtraction:
    """Test model matrix extraction and tier enforcement."""

    def test_tier_a_features_count_and_names(self) -> None:
        tier_a = get_tier_a_feature_names()
        assert len(tier_a) == 13
        assert "return_1d" in tier_a
        assert "rsi_14" in tier_a
        assert "vol_realized_20d" in tier_a

    def test_load_ml_dataset_pre_final_quarantine(self) -> None:
        """Pre-final dataset must not load any dates in the final holdout (2025-2026)."""
        df_events, X, y, feature_names = load_ml_dataset(
            start_date="2009-05-01",
            end_date="2024-12-31",
        )
        assert len(feature_names) == 13
        assert X.shape[1] == 13
        assert len(df_events) == len(X) == len(y)
        # Verify holdout boundary
        max_ts = df_events["timestamp"].max()
        assert max_ts <= pd.Timestamp("2024-12-31 23:59:59", tz="America/New_York")
        assert (df_events["timestamp"] >= pd.Timestamp("2025-01-01", tz="America/New_York")).sum() == 0


class TestModelTrainingAndProbabilities:
    """Test baseline model creation, fitting, and prediction."""

    @pytest.fixture
    def synthetic_data(self) -> tuple[pd.DataFrame, pd.Series]:
        rng = np.random.RandomState(42)
        X = pd.DataFrame(rng.normal(size=(50, 13)), columns=[f"f_{i}" for i in range(13)])
        # Insert intentional NaNs to test imputation
        X.iloc[0, 0] = np.nan
        y = pd.Series((rng.uniform(size=50) > 0.8).astype(int))
        return X, y

    def test_logistic_regression_fit_and_predict(self, synthetic_data) -> None:
        X, y = synthetic_data
        model = create_logistic_regression(c=1.0)
        model.fit(X, y)
        probs = model.predict_proba(X)[:, 1]
        assert len(probs) == len(y)
        assert (probs >= 0.0).all() and (probs <= 1.0).all()

    def test_random_forest_fit_and_predict(self, synthetic_data) -> None:
        X, y = synthetic_data
        model = create_random_forest(n_estimators=10, max_depth=3)
        model.fit(X, y)
        probs = model.predict_proba(X)[:, 1]
        assert len(probs) == len(y)
        assert (probs >= 0.0).all() and (probs <= 1.0).all()

    def test_xgboost_fit_and_predict(self, synthetic_data) -> None:
        X, y = synthetic_data
        model = create_xgboost(max_depth=2, n_estimators=10)
        model.fit(X, y)
        probs = model.predict_proba(X)[:, 1]
        assert len(probs) == len(y)
        assert (probs >= 0.0).all() and (probs <= 1.0).all()


class TestMetricsCalculations:
    """Test ML metrics and economic performance backtesting."""

    def test_compute_ml_metrics(self) -> None:
        y_true = [0, 1, 0, 1, 0]
        y_prob = [0.1, 0.8, 0.2, 0.9, 0.3]
        metrics = compute_ml_metrics(y_true, y_prob, threshold=0.50)
        assert metrics.trade_count == 5
        assert metrics.positive_class_count == 2
        assert metrics.precision == 1.0
        assert metrics.recall == 1.0
        assert metrics.f1_score == 1.0
        assert metrics.log_loss > 0.0

    def test_compute_performance_metrics(self) -> None:
        returns = [0.02, -0.01, 0.015, -0.005]
        metrics_base = compute_performance_metrics(
            trade_returns=returns,
            total_trades_count=4,
            n_sessions=100,
            friction=BASE_FRICTION,
        )
        assert metrics_base.total_trades == 4
        assert metrics_base.trades_taken == 4
        assert metrics_base.filter_rate == 0.0
        assert metrics_base.win_rate > 0.0
        assert metrics_base.cumulative_return != 0.0
