"""
tests.test_inference
====================
Unit tests for the historical research inference engine.

Verifies:
  - Historical candidate scoring.
  - Snapshot evaluation semantics (no lookahead, historical research semantics only).
  - Proper output schema in HistoricalTradeEvaluation.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.features.tier_a import TIER_A_FEATURE_NAMES
from src.inference.engine import (
    HistoricalResearchInferenceEngine,
    HistoricalTradeEvaluation,
    score_historical_candidate,
)
from src.models.frozen_model import FrozenRandomForestMetaModel


class TestInferenceEngine:
    """Test suite for historical research inference engine."""

    def test_score_historical_candidate(self) -> None:
        """Verify historical scoring returns expected dictionary structure."""
        np.random.seed(42)
        X = pd.DataFrame(np.random.randn(40, 13), columns=TIER_A_FEATURE_NAMES)
        y = pd.Series(np.random.randint(0, 2, 40))

        model = FrozenRandomForestMetaModel()
        model.fit(X, y)

        sample_obs = {col: 0.5 for col in TIER_A_FEATURE_NAMES}
        score = score_historical_candidate(sample_obs, model=model, threshold=0.50)

        assert "predicted_prob" in score
        assert "threshold" in score
        assert "take_trade" in score
        assert 0.0 <= score["predicted_prob"] <= 1.0

    def test_evaluate_historical_snapshot(self) -> None:
        """Verify full historical snapshot evaluation."""
        np.random.seed(42)
        n = 60
        close = np.cumprod(1 + np.random.normal(0.0005, 0.01, n)) * 1000.0
        high = close * (1 + np.random.uniform(0.001, 0.005, n))
        low = close * (1 - np.random.uniform(0.001, 0.005, n))
        open_p = (high + low) / 2.0
        volume = np.random.randint(10000, 50000, n)
        dates = pd.date_range("2020-01-01", periods=n, freq="B")

        df = pd.DataFrame({"timestamp": dates, "open": open_p, "high": high, "low": low, "close": close, "volume": volume})

        # Fit model
        X_train = pd.DataFrame(np.random.randn(40, 13), columns=TIER_A_FEATURE_NAMES)
        y_train = pd.Series(np.random.randint(0, 2, 40))
        model = FrozenRandomForestMetaModel().fit(X_train, y_train)

        engine = HistoricalResearchInferenceEngine(model=model)
        eval_result = engine.evaluate_historical_snapshot(df, threshold=0.50)

        assert isinstance(eval_result, HistoricalTradeEvaluation)
        assert eval_result.signal_side in {-1, 0, 1}
        assert eval_result.decision_threshold == 0.50
