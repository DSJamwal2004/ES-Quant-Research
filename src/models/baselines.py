"""
src.models.baselines
====================
Baseline Machine Learning Meta-Models and Multimodal Dataset Extractor for ES Futures.

Models:
  - E1: Regularized Logistic Regression (Linear baseline with fold-safe SimpleImputer + StandardScaler)
  - E2: Random Forest Classifier (Nonlinear bagging baseline with SimpleImputer)
  - E3: XGBoost Classifier (Gradient boosted trees on Technical Tier A)
  - E4: XGBoost on Technical Tier A + Macroeconomic features (ALFRED)
  - E5: XGBoost on Technical Tier A + Financial News Sentiment (FinBERT)
  - E6: Full Multimodal XGBoost (Technical + Macro + News)

Strict Anti-Leakage Contracts:
  - Extracts only verified feature sets for the specified experiment tier.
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
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # xgboost is optional at runtime (not in requirements-api.txt)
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


def get_macro_feature_names() -> list[str]:
    """Return the 10 point-in-time macroeconomic feature names."""
    return [
        "t10y2y", "t10y2y_change_5d", "t10y2y_change_20d",
        "dff", "dff_change_5d", "dff_change_20d",
        "vix", "vix_change_5d", "vix_change_20d", "vix_percentile",
    ]


def get_news_feature_names() -> list[str]:
    """Return the 6 FinBERT financial news sentiment feature names."""
    return [
        "news_count", "sentiment_mean", "sentiment_net",
        "sentiment_ewma_5", "sentiment_ewma_20", "sentiment_momentum",
    ]


def load_ml_dataset(
    start_date: str | pd.Timestamp = "2009-05-01",
    end_date: str | pd.Timestamp = "2024-12-31",
    features_path: Path | None = None,
    meta_labels_path: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, list[str]]:
    """Backward-compatible loader for Tier A technical features alone (E3)."""
    return load_multimodal_dataset(
        experiment_type="E3",
        start_date=start_date,
        end_date=end_date,
        features_path=features_path,
        meta_labels_path=meta_labels_path,
    )


def load_multimodal_dataset(
    experiment_type: str = "E3",
    start_date: str | pd.Timestamp = "2009-05-01",
    end_date: str | pd.Timestamp = "2024-12-31",
    features_path: Path | None = None,
    macro_path: Path | None = None,
    news_path: Path | None = None,
    meta_labels_path: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, list[str]]:
    """Load multimodal model matrix for E3, E4, E5, or E6 with anti-leakage quarantine.

    Parameters
    ----------
    experiment_type : {'E3', 'E4', 'E5', 'E6'}
        Experiment tier to load features for.
    start_date : str or pd.Timestamp
        Inclusive start timestamp.
    end_date : str or pd.Timestamp
        Inclusive end timestamp (strictly <= 2024-12-31 for pre-final studies).

    Returns
    -------
    tuple[pd.DataFrame, pd.DataFrame, pd.Series, list[str]]
        - df_events: Metadata dataframe (timestamps, prices, returns, trade side)
        - X: Feature matrix for the requested experiment
        - y: Target series (meta_label)
        - feature_names: List of column names in X
    """
    if features_path is None:
        features_path = PROJECT_ROOT / "data" / "processed" / "es_features_full.parquet"
    if macro_path is None:
        macro_path = PROJECT_ROOT / "data" / "processed" / "es_macro_features_full.parquet"
    if news_path is None:
        news_path = PROJECT_ROOT / "data" / "processed" / "es_news_features_full.parquet"
    if meta_labels_path is None:
        meta_labels_path = PROJECT_ROOT / "data" / "processed" / "es_meta_labels_full.parquet"

    df_feat = pd.read_parquet(features_path)
    df_meta = pd.read_parquet(meta_labels_path)

    # Base merge
    df_merged = pd.merge(df_feat, df_meta, left_on="timestamp", right_on="signal_timestamp", how="inner")

    # Add macro if requested
    if experiment_type in ["E4", "E6"]:
        df_macro = pd.read_parquet(macro_path)
        df_merged = pd.merge(df_merged, df_macro, on="timestamp", how="left")

    # Add news if requested
    if experiment_type in ["E5", "E6"]:
        df_news = pd.read_parquet(news_path)
        df_merged = pd.merge(df_merged, df_news, on="timestamp", how="left")

    # Filter to active candidate trades
    df_merged = df_merged[df_merged["bb_signal"] != 0].copy()

    # Filter temporal window
    t_start = pd.Timestamp(start_date)
    if t_start.tz is None:
        t_start = t_start.tz_localize("America/New_York")
    t_end = pd.Timestamp(end_date)
    if t_end.tz is None:
        t_end = t_end.tz_localize("America/New_York")
    t_end = t_end + pd.Timedelta(days=1) - pd.Timedelta(nanoseconds=1)

    mask = (df_merged["timestamp"] >= t_start) & (df_merged["timestamp"] <= t_end)
    df_events = df_merged[mask].sort_values("timestamp").reset_index(drop=True)

    tier_a_cols = get_tier_a_feature_names()
    macro_cols = get_macro_feature_names()
    news_cols = get_news_feature_names()

    if experiment_type == "E3":
        selected_cols = tier_a_cols
    elif experiment_type == "E4":
        selected_cols = tier_a_cols + macro_cols
    elif experiment_type == "E5":
        selected_cols = tier_a_cols + news_cols
    elif experiment_type == "E6":
        selected_cols = tier_a_cols + macro_cols + news_cols
    else:
        raise ValueError(f"Unknown experiment_type: {experiment_type}")

    for col in selected_cols:
        if col not in df_events.columns:
            raise KeyError(f"Feature '{col}' missing for experiment {experiment_type}!")

    X = df_events[selected_cols].copy()
    y = df_events["meta_label"].astype(int).copy()

    return df_events, X, y, selected_cols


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
    max_depth: int = 2,
    learning_rate: float = 0.03,
    n_estimators: int = 50,
    subsample: float = 0.8,
    colsample_bytree: float = 0.8,
    min_child_weight: int = 3,
    random_state: int = 42,
) -> xgb.XGBClassifier:
    """Create conservative regularized XGBoost classifier."""
    import xgboost as xgb  # lazy: keeps the API image free of xgboost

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
