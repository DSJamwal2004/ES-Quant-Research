"""
tests.test_frozen_model
=======================
Unit tests for the Protocol 2.0 frozen Random Forest meta-model module.

Verifies:
  - Exact hyperparameter configuration (100 trees, depth 3, min_samples_leaf 5, random_state 42).
  - SimpleImputer pipeline integration.
  - Predict_proba returns values in [0, 1].
  - Threshold application (tau = 0.50).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.features.tier_a import TIER_A_FEATURE_NAMES
from src.models.frozen_model import (
    FrozenRFConfig,
    FrozenRandomForestMetaModel,
    build_frozen_rf_pipeline,
)


class TestFrozenRandomForestModel:
    """Test suite for frozen Random Forest meta-model."""

    def test_pipeline_hyperparameters(self) -> None:
        """Verify frozen pipeline components and parameters."""
        pipe = build_frozen_rf_pipeline()
        assert "imputer" in pipe.named_steps
        assert "clf" in pipe.named_steps
        clf = pipe.named_steps["clf"]
        assert clf.n_estimators == 100
        assert clf.max_depth == 3
        assert clf.min_samples_leaf == 5
        assert clf.random_state == 42

    def test_fit_predict_and_scoring(self) -> None:
        """Verify model fit, prediction, probability range, and candidate scoring."""
        np.random.seed(42)
        n = 50
        X = pd.DataFrame(np.random.randn(n, 13), columns=TIER_A_FEATURE_NAMES)
        y = pd.Series(np.random.randint(0, 2, n))

        model = FrozenRandomForestMetaModel()
        model.fit(X, y)
        assert model.is_fitted

        probs = model.predict_proba(X)
        assert len(probs) == n
        assert np.all(probs >= 0.0) and np.all(probs <= 1.0)

        preds = model.predict(X, threshold=0.50)
        assert len(preds) == n
        assert set(np.unique(preds)).issubset({0, 1})

        # Test single candidate scoring
        obs = X.iloc[0]
        score = model.score_candidate(obs, threshold=0.50)
        assert "predicted_prob" in score
        assert "threshold" in score
        assert "take_trade" in score
        assert score["take_trade"] == bool(score["predicted_prob"] >= 0.50)
