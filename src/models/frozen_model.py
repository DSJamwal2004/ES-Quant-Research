"""
src.models.frozen_model
=======================
Authoritative Implementation of Protocol 2.0 Frozen Random Forest Meta-Model.

Model Specifications:
---------------------
- Algorithm       : Random Forest Classifier (100 shallow bagging trees)
- Hyperparameters : n_estimators=100, max_depth=3, min_samples_leaf=5, random_state=42
- Preprocessing   : Median SimpleImputer (sklearn.impute.SimpleImputer)
- Feature Set     : Frozen 13 Tier-A Technical Features
- Decision Policy : P(success) >= 0.50 (Raw Probabilities)
- Training Partition: TRAIN Only (2009-05-01 to 2019-12-31)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline

from src.features.tier_a import TIER_A_FEATURE_NAMES, get_tier_a_feature_names


@dataclass(frozen=True)
class FrozenRFConfig:
    """Hyperparameter configuration for frozen Protocol 2.0 Random Forest."""
    n_estimators: int = 100
    max_depth: int = 3
    min_samples_leaf: int = 5
    random_state: int = 42
    default_threshold: float = 0.50


def build_frozen_rf_pipeline(config: FrozenRFConfig | None = None) -> Pipeline:
    """Construct the scikit-learn Pipeline with SimpleImputer and RandomForestClassifier."""
    cfg = config or FrozenRFConfig()
    return Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("clf", RandomForestClassifier(
            n_estimators=cfg.n_estimators,
            max_depth=cfg.max_depth,
            min_samples_leaf=cfg.min_samples_leaf,
            random_state=cfg.random_state,
        )),
    ])


class FrozenRandomForestMetaModel:
    """Authoritative Protocol 2.0 Frozen Random Forest Meta-Model Engine."""

    def __init__(self, config: FrozenRFConfig | None = None) -> None:
        self.config = config or FrozenRFConfig()
        self.feature_names = get_tier_a_feature_names()
        self.pipeline = build_frozen_rf_pipeline(self.config)
        self.is_fitted = False

    def fit(self, X: pd.DataFrame | np.ndarray, y: pd.Series | np.ndarray) -> "FrozenRandomForestMetaModel":
        """
        Fit the frozen Random Forest meta-model on training features and meta-labels.

        Parameters
        ----------
        X : pd.DataFrame or np.ndarray
            Feature matrix with 13 Tier-A features.
        y : pd.Series or np.ndarray
            Binary meta-labels (1 = success, 0 = failure).
        """
        if isinstance(X, pd.DataFrame):
            X_mat = X[self.feature_names].values if all(c in X.columns for c in self.feature_names) else X.values
        else:
            X_mat = X

        self.pipeline.fit(X_mat, y)
        self.is_fitted = True
        return self

    def predict_proba(self, X: pd.DataFrame | np.ndarray) -> np.ndarray:
        """
        Predict probability of trade success P(success = 1 | X).

        Parameters
        ----------
        X : pd.DataFrame or np.ndarray

        Returns
        -------
        np.ndarray
            1D array of success probabilities.
        """
        if not self.is_fitted:
            raise RuntimeError("Model is not fitted. Call fit() before predict_proba().")

        if isinstance(X, pd.DataFrame):
            X_mat = X[self.feature_names].values if all(c in X.columns for c in self.feature_names) else X.values
        else:
            X_mat = X

        probs = self.pipeline.predict_proba(X_mat)
        return probs[:, 1]

    def predict(self, X: pd.DataFrame | np.ndarray, threshold: float | None = None) -> np.ndarray:
        """
        Predict binary trade execution decision (1 = Execute Trade, 0 = Reject/Filter).

        Parameters
        ----------
        X : pd.DataFrame or np.ndarray
        threshold : float, optional
            Decision threshold (defaults to 0.50).

        Returns
        -------
        np.ndarray
            Binary array of execution decisions.
        """
        tau = threshold if threshold is not None else self.config.default_threshold
        p = self.predict_proba(X)
        return (p >= tau).astype(int)

    def score_candidate(self, feature_dict_or_series: dict[str, float] | pd.Series, threshold: float | None = None) -> dict[str, Any]:
        """
        Score a single candidate trade observation for historical research analysis.

        Parameters
        ----------
        feature_dict_or_series : dict or pd.Series
            Single observation containing the 13 Tier-A features.
        threshold : float, optional
            Decision threshold (defaults to 0.50).

        Returns
        -------
        dict
            Structured scoring result:
              - 'predicted_prob': float
              - 'threshold': float
              - 'take_trade': bool
        """
        tau = threshold if threshold is not None else self.config.default_threshold
        if isinstance(feature_dict_or_series, dict):
            row = [feature_dict_or_series.get(col, np.nan) for col in self.feature_names]
        elif isinstance(feature_dict_or_series, pd.Series):
            row = [feature_dict_or_series.get(col, np.nan) for col in self.feature_names]
        else:
            raise TypeError("Input must be a dict or pd.Series.")

        X_mat = np.array([row])
        p = float(self.predict_proba(X_mat)[0])
        return {
            "predicted_prob": round(p, 4),
            "threshold": tau,
            "take_trade": bool(p >= tau),
        }
