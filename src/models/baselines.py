"""
src.models.baselines
====================
Baseline Machine Learning Meta-Models and Model Dataset Extractor for ES Futures.

Models:
  - E1: Regularized Logistic Regression (Linear baseline with fold-safe SimpleImputer + StandardScaler)
  - E2: Random Forest Classifier (Nonlinear bagging baseline with SimpleImputer)
  - E3: XGBoost Classifier (Gradient boosted trees)

Strict Anti-Leakage Contracts:
  - Extracts ONLY Tier A features from configs/ml_features.yaml.
  - Excludes all future-derived, barrier, or exit columns from feature matrix X.
  - Enforces temporal split boundaries and quarantine of the final holdout.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    brier_score_loss,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
    precision_recall_curve,
    auc,
)
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
import yaml
import xgboost as xgb

from src.data.config_loader import PROJECT_ROOT


@dataclass
class MLMetrics:
    """Standard probabilistic and classification evaluation metrics."""
    log_loss: float
    brier_score: float
    pr_auc: float
    roc_auc: float
    precision: float
    recall: float
    f1_score: float
    trade_count: int
    positive_class_count: int

    def to_dict(self) -> dict[str, float | int]:
        return {
            "log_loss": round(self.log_loss, 4),
            "brier_score": round(self.brier_score, 4),
            "pr_auc": round(self.pr_auc, 4),
            "roc_auc": round(self.roc_auc, 4),
            "precision": round(self.precision, 4),
            "recall": round(self.recall, 4),
            "f1_score": round(self.f1_score, 4),
            "trade_count": self.trade_count,
            "positive_class_count": self.positive_class_count,
        }


def get_tier_a_feature_names() -> list[str]:
    """Load the frozen 13 Tier A feature names from configs/ml_features.yaml."""
    yaml_path = PROJECT_ROOT / "configs" / "ml_features.yaml"
    with open(yaml_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)
    return [item["name"] for item in config["tier_a_core"]]


def load_ml_dataset(
    start_date: str | pd.Timestamp = "2009-05-01",
    end_date: str | pd.Timestamp = "2024-12-31",  # Defaults to pre-holdout
    features_path: Path | None = None,
    meta_labels_path: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, list[str]]:
    """Load model matrix containing only Tier A features and meta-labels for candidate trades.

    Parameters
    ----------
    start_date : str or pd.Timestamp
        Inclusive start timestamp.
    end_date : str or pd.Timestamp
        Inclusive end timestamp (strictly <= 2024-12-31 for pre-final studies).
    features_path : Path, optional
        Path to es_features_full.parquet.
    meta_labels_path : Path, optional
        Path to es_meta_labels_full.parquet.

    Returns
    -------
    tuple[pd.DataFrame, pd.DataFrame, pd.Series, list[str]]
        - df_events: Metadata dataframe (timestamps, prices, returns, trade side)
        - X: Feature matrix with only Tier A features
        - y: Target series (meta_label)
        - feature_names: List of Tier A column names
    """
    if features_path is None:
        features_path = PROJECT_ROOT / "data" / "processed" / "es_features_full.parquet"
    if meta_labels_path is None:
        meta_labels_path = PROJECT_ROOT / "data" / "processed" / "es_meta_labels_full.parquet"

    df_feat = pd.read_parquet(features_path)
    df_meta = pd.read_parquet(meta_labels_path)

    # Merge on decision timestamp
    df_merged = pd.merge(
        df_feat,
        df_meta,
        left_on="timestamp",
        right_on="signal_timestamp",
        how="inner",
    )

    # Filter to active candidate trades
    df_merged = df_merged[df_merged["bb_signal"] != 0].copy()

    # Filter temporal window
    t_start = pd.Timestamp(start_date)
    if t_start.tz is None:
        t_start = t_start.tz_localize("America/New_York")
    t_end = pd.Timestamp(end_date)
    if t_end.tz is None:
        t_end = t_end.tz_localize("America/New_York")

    # If date-only strings like 2024-12-31 are passed, include the whole day
    t_end = t_end + pd.Timedelta(days=1) - pd.Timedelta(nanoseconds=1)

    mask = (df_merged["timestamp"] >= t_start) & (df_merged["timestamp"] <= t_end)
    df_events = df_merged[mask].sort_values("timestamp").reset_index(drop=True)

    tier_a_features = get_tier_a_feature_names()
    for col in tier_a_features:
        if col not in df_events.columns:
            raise KeyError(f"Required Tier A feature '{col}' missing from feature dataset!")

    X = df_events[tier_a_features].copy()
    y = df_events["meta_label"].astype(int).copy()

    return df_events, X, y, tier_a_features


def compute_ml_metrics(
    y_true: Sequence[int],
    y_prob: Sequence[float],
    threshold: float = 0.50,
) -> MLMetrics:
    """Calculate standard ML performance metrics."""
    y_t = np.array(y_true, dtype=int)
    y_p = np.clip(np.array(y_prob, dtype=float), 1e-7, 1.0 - 1e-7)
    y_pred = (y_p >= threshold).astype(int)

    n_samples = len(y_t)
    n_pos = int(np.sum(y_t))

    if n_samples == 0:
        return MLMetrics(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0, 0)

    # Loss & Calibration
    ll = float(log_loss(y_t, y_p, labels=[0, 1]))
    brier = float(brier_score_loss(y_t, y_p))

    # Ranking
    try:
        roc_val = float(roc_auc_score(y_t, y_p)) if len(np.unique(y_t)) > 1 else 0.5
    except Exception:
        roc_val = 0.5

    try:
        precision_arr, recall_arr, _ = precision_recall_curve(y_t, y_p)
        pr_auc_val = float(auc(recall_arr, precision_arr))
    except Exception:
        pr_auc_val = 0.0

    # Classification at threshold
    prec = float(precision_score(y_t, y_pred, zero_division=0))
    rec = float(recall_score(y_t, y_pred, zero_division=0))
    f1 = float(f1_score(y_t, y_pred, zero_division=0))

    return MLMetrics(
        log_loss=ll,
        brier_score=brier,
        pr_auc=pr_auc_val,
        roc_auc=roc_val,
        precision=prec,
        recall=rec,
        f1_score=f1,
        trade_count=n_samples,
        positive_class_count=n_pos,
    )


def create_logistic_regression(c: float = 1.0, random_state: int = 42) -> Pipeline:
    """Create fold-safe Logistic Regression pipeline with SimpleImputer and StandardScaler."""
    return Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
        ("clf", LogisticRegression(C=c, solver="lbfgs", max_iter=1000, random_state=random_state)),
    ])


def create_random_forest(
    n_estimators: int = 100,
    max_depth: int = 4,
    min_samples_leaf: int = 5,
    random_state: int = 42,
) -> Pipeline:
    """Create conservative Random Forest pipeline with SimpleImputer."""
    return Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("clf", RandomForestClassifier(
            n_estimators=n_estimators,
            max_depth=max_depth,
            min_samples_leaf=min_samples_leaf,
            random_state=random_state,
            n_jobs=-1,
        )),
    ])


def create_xgboost(
    max_depth: int = 3,
    learning_rate: float = 0.05,
    n_estimators: int = 75,
    subsample: float = 0.8,
    colsample_bytree: float = 0.8,
    min_child_weight: int = 3,
    random_state: int = 42,
) -> xgb.XGBClassifier:
    """Create conservative regularized XGBoost classifier."""
    return xgb.XGBClassifier(
        max_depth=max_depth,
        learning_rate=learning_rate,
        n_estimators=n_estimators,
        subsample=subsample,
        colsample_bytree=colsample_bytree,
        min_child_weight=min_child_weight,
        random_state=random_state,
        eval_metric="logloss",
        n_jobs=-1,
    )
