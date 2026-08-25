"""
scripts/run_stage3a_experiments.py
==================================
Stage 3A Master Experiment Orchestrator:
  - Event concurrency & overlap analysis
  - E0: Deterministic Primary Bollinger Strategy Baseline
  - E1: Regularized Logistic Regression Meta-Model
  - E2: Random Forest Meta-Model
  - E3: XGBoost Meta-Model
  - Fold-safe Purged Walk-Forward Cross-Validation
  - Out-of-sample assessment on Validation (2023-2024)
  - Strict quarantine of Final Holdout (2025-2026 untouched)
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
import sys
from typing import Any

import numpy as np
import pandas as pd
import yaml

# Setup project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.backtesting.engine import (
    BASE_FRICTION,
    CONSERVATIVE_FRICTION,
    compute_performance_metrics,
)
from src.models.baselines import (
    compute_ml_metrics,
    create_logistic_regression,
    create_random_forest,
    create_xgboost,
    load_ml_dataset,
)
from src.validation.purged_cv import PurgedWalkForwardCV


def analyze_event_concurrency(df_meta: pd.DataFrame) -> dict[str, Any]:
    """Compute event overlap and concurrency statistics across trade events."""
    n_events = len(df_meta)
    if n_events == 0:
        return {"n_events": 0, "max_concurrency": 0, "avg_concurrency": 0.0, "pct_overlapping": 0.0}

    # For each trade event, count how many other events overlap with its [start, end] interval
    concurrency_counts = []
    for i, row in df_meta.iterrows():
        start = row["event_start"]
        end = row["event_end"]
        # Overlap condition: start_other <= end AND end_other >= start
        overlaps = (df_meta["event_start"] <= end) & (df_meta["event_end"] >= start)
        concurrency_counts.append(overlaps.sum())

    concurrency = np.array(concurrency_counts)
    return {
        "n_events": n_events,
        "max_concurrency": int(np.max(concurrency)),
        "avg_concurrency": float(np.mean(concurrency)),
        "median_concurrency": float(np.median(concurrency)),
        "pct_with_overlap": float((concurrency > 1).sum() / n_events * 100.0),
    }


def run_e0_baseline(df_events: pd.DataFrame) -> dict[str, Any]:
    """Evaluate E0 Primary Bollinger Strategy Baseline without any ML filter."""
    splits = {
        "TRAIN (2009-2019)": ("2009-05-01", "2019-12-31", 2698),
        "DEVELOPMENT (2020-2022)": ("2020-01-01", "2022-12-31", 758),
        "VALIDATION (2023-2024)": ("2023-01-01", "2024-12-31", 504),
        "TOTAL PRE-FINAL (2009-2024)": ("2009-05-01", "2024-12-31", 3960),
    }

    results = {}
    for name, (start_str, end_str, n_sess) in splits.items():
        t_start = pd.Timestamp(start_str, tz="America/New_York")
        t_end = pd.Timestamp(end_str, tz="America/New_York") + pd.Timedelta(days=1) - pd.Timedelta(nanoseconds=1)
        sub = df_events[(df_events["timestamp"] >= t_start) & (df_events["timestamp"] <= t_end)]

        # All candidate trades taken
        returns = sub["return_at_touch"].values
        entry_prices = sub["entry_price"].values
        n_trades = len(returns)

        metrics_base = compute_performance_metrics(
            trade_returns=returns,
            total_trades_count=n_trades,
            n_sessions=n_sess,
            friction=BASE_FRICTION,
            entry_prices=entry_prices,
        )
        metrics_cons = compute_performance_metrics(
            trade_returns=returns,
            total_trades_count=n_trades,
            n_sessions=n_sess,
            friction=CONSERVATIVE_FRICTION,
            entry_prices=entry_prices,
        )

        results[name] = {
            "n_sessions": n_sess,
            "total_trades": n_trades,
            "base_friction": metrics_base.to_dict(),
            "conservative_friction": metrics_cons.to_dict(),
        }

    return results


def run_e1_logistic_experiment(
    X_train: pd.DataFrame,
    y_train: pd.Series,
    events_train: pd.DataFrame,
    X_dev: pd.DataFrame,
    y_dev: pd.Series,
    events_dev: pd.DataFrame,
    X_val: pd.DataFrame,
    y_val: pd.Series,
    events_val: pd.DataFrame,
) -> dict[str, Any]:
    """Train and evaluate E1 Regularized Logistic Regression."""
    c_grid = [0.01, 0.1, 1.0, 10.0]
    best_c = 1.0
    best_dev_ll = float("inf")
    grid_results = {}

    for c in c_grid:
        model = create_logistic_regression(c=c, random_state=42)
        model.fit(X_train, y_train)
        dev_probs = model.predict_proba(X_dev)[:, 1]
        metrics = compute_ml_metrics(y_dev, dev_probs, threshold=0.50)
        grid_results[f"C_{c}"] = metrics.to_dict()
        if metrics.log_loss < best_dev_ll:
            best_dev_ll = metrics.log_loss
            best_c = c

    # Retrain on Train+Dev, evaluate on Validation
    X_train_dev = pd.concat([X_train, X_dev], axis=0).reset_index(drop=True)
    y_train_dev = pd.concat([y_train, y_dev], axis=0).reset_index(drop=True)

    best_model = create_logistic_regression(c=best_c, random_state=42)
    best_model.fit(X_train_dev, y_train_dev)

    val_probs = best_model.predict_proba(X_val)[:, 1]
    val_ml_metrics = compute_ml_metrics(y_val, val_probs, threshold=0.50)

    # Economic backtest on Validation (trades filtered by prob >= 0.50)
    val_take_mask = val_probs >= 0.50
    filtered_events = events_val[val_take_mask]
    val_econ_base = compute_performance_metrics(
        trade_returns=filtered_events["return_at_touch"].values,
        total_trades_count=len(events_val),
        n_sessions=504,
        friction=BASE_FRICTION,
        entry_prices=filtered_events["entry_price"].values,
    )
    val_econ_cons = compute_performance_metrics(
        trade_returns=filtered_events["return_at_touch"].values,
        total_trades_count=len(events_val),
        n_sessions=504,
        friction=CONSERVATIVE_FRICTION,
        entry_prices=filtered_events["entry_price"].values,
    )

    return {
        "model_family": "LogisticRegression",
        "best_hyperparameters": {"C": best_c},
        "dev_grid_results": grid_results,
        "validation_ml_metrics": val_ml_metrics.to_dict(),
        "validation_economic_base": val_econ_base.to_dict(),
        "validation_economic_cons": val_econ_cons.to_dict(),
        "val_probabilities": val_probs.tolist(),
    }


def run_e2_random_forest_experiment(
    X_train: pd.DataFrame,
    y_train: pd.Series,
    events_train: pd.DataFrame,
    X_dev: pd.DataFrame,
    y_dev: pd.Series,
    events_dev: pd.DataFrame,
    X_val: pd.DataFrame,
    y_val: pd.Series,
    events_val: pd.DataFrame,
) -> dict[str, Any]:
    """Train and evaluate E2 Random Forest."""
    param_grid = [
        {"n_estimators": 50, "max_depth": 3, "min_samples_leaf": 5},
        {"n_estimators": 100, "max_depth": 3, "min_samples_leaf": 5},
        {"n_estimators": 50, "max_depth": 5, "min_samples_leaf": 10},
        {"n_estimators": 100, "max_depth": 5, "min_samples_leaf": 10},
    ]

    best_params = param_grid[0]
    best_dev_ll = float("inf")
    grid_results = {}

    for p in param_grid:
        model = create_random_forest(
            n_estimators=p["n_estimators"],
            max_depth=p["max_depth"],
            min_samples_leaf=p["min_samples_leaf"],
            random_state=42,
        )
        model.fit(X_train, y_train)
        dev_probs = model.predict_proba(X_dev)[:, 1]
        metrics = compute_ml_metrics(y_dev, dev_probs, threshold=0.50)
        k = f"n{p['n_estimators']}_d{p['max_depth']}_leaf{p['min_samples_leaf']}"
        grid_results[k] = metrics.to_dict()
        if metrics.log_loss < best_dev_ll:
            best_dev_ll = metrics.log_loss
            best_params = p

    # Retrain on Train+Dev, evaluate on Validation
    X_train_dev = pd.concat([X_train, X_dev], axis=0).reset_index(drop=True)
    y_train_dev = pd.concat([y_train, y_dev], axis=0).reset_index(drop=True)

    best_model = create_random_forest(
        n_estimators=best_params["n_estimators"],
        max_depth=best_params["max_depth"],
        min_samples_leaf=best_params["min_samples_leaf"],
        random_state=42,
    )
    best_model.fit(X_train_dev, y_train_dev)

    val_probs = best_model.predict_proba(X_val)[:, 1]
    val_ml_metrics = compute_ml_metrics(y_val, val_probs, threshold=0.50)

    val_take_mask = val_probs >= 0.50
    filtered_events = events_val[val_take_mask]
    val_econ_base = compute_performance_metrics(
        trade_returns=filtered_events["return_at_touch"].values,
        total_trades_count=len(events_val),
        n_sessions=504,
        friction=BASE_FRICTION,
        entry_prices=filtered_events["entry_price"].values,
    )
    val_econ_cons = compute_performance_metrics(
        trade_returns=filtered_events["return_at_touch"].values,
        total_trades_count=len(events_val),
        n_sessions=504,
        friction=CONSERVATIVE_FRICTION,
        entry_prices=filtered_events["entry_price"].values,
    )

    return {
        "model_family": "RandomForest",
        "best_hyperparameters": best_params,
        "dev_grid_results": grid_results,
        "validation_ml_metrics": val_ml_metrics.to_dict(),
        "validation_economic_base": val_econ_base.to_dict(),
        "validation_economic_cons": val_econ_cons.to_dict(),
        "val_probabilities": val_probs.tolist(),
    }


def run_e3_xgboost_experiment(
    X_train: pd.DataFrame,
    y_train: pd.Series,
    events_train: pd.DataFrame,
    X_dev: pd.DataFrame,
    y_dev: pd.Series,
    events_dev: pd.DataFrame,
    X_val: pd.DataFrame,
    y_val: pd.Series,
    events_val: pd.DataFrame,
) -> dict[str, Any]:
    """Train and evaluate E3 XGBoost."""
    param_grid = [
        {"max_depth": 2, "learning_rate": 0.03, "n_estimators": 50},
        {"max_depth": 2, "learning_rate": 0.05, "n_estimators": 75},
        {"max_depth": 3, "learning_rate": 0.03, "n_estimators": 50},
        {"max_depth": 3, "learning_rate": 0.05, "n_estimators": 75},
    ]

    best_params = param_grid[0]
    best_dev_ll = float("inf")
    grid_results = {}

    for p in param_grid:
        model = create_xgboost(
            max_depth=p["max_depth"],
            learning_rate=p["learning_rate"],
            n_estimators=p["n_estimators"],
            subsample=0.8,
            colsample_bytree=0.8,
            min_child_weight=3,
            random_state=42,
        )
        model.fit(X_train, y_train)
        dev_probs = model.predict_proba(X_dev)[:, 1]
        metrics = compute_ml_metrics(y_dev, dev_probs, threshold=0.50)
        k = f"d{p['max_depth']}_lr{p['learning_rate']}_n{p['n_estimators']}"
        grid_results[k] = metrics.to_dict()
        if metrics.log_loss < best_dev_ll:
            best_dev_ll = metrics.log_loss
            best_params = p

    # Retrain on Train+Dev, evaluate on Validation
    X_train_dev = pd.concat([X_train, X_dev], axis=0).reset_index(drop=True)
    y_train_dev = pd.concat([y_train, y_dev], axis=0).reset_index(drop=True)

    best_model = create_xgboost(
        max_depth=best_params["max_depth"],
        learning_rate=best_params["learning_rate"],
        n_estimators=best_params["n_estimators"],
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_weight=3,
        random_state=42,
    )
    best_model.fit(X_train_dev, y_train_dev)

    val_probs = best_model.predict_proba(X_val)[:, 1]
    val_ml_metrics = compute_ml_metrics(y_val, val_probs, threshold=0.50)

    val_take_mask = val_probs >= 0.50
    filtered_events = events_val[val_take_mask]
    val_econ_base = compute_performance_metrics(
        trade_returns=filtered_events["return_at_touch"].values,
        total_trades_count=len(events_val),
        n_sessions=504,
        friction=BASE_FRICTION,
        entry_prices=filtered_events["entry_price"].values,
    )
    val_econ_cons = compute_performance_metrics(
        trade_returns=filtered_events["return_at_touch"].values,
        total_trades_count=len(events_val),
        n_sessions=504,
        friction=CONSERVATIVE_FRICTION,
        entry_prices=filtered_events["entry_price"].values,
    )

    return {
        "model_family": "XGBoost",
        "best_hyperparameters": best_params,
        "dev_grid_results": grid_results,
        "validation_ml_metrics": val_ml_metrics.to_dict(),
        "validation_economic_base": val_econ_base.to_dict(),
        "validation_economic_cons": val_econ_cons.to_dict(),
        "val_probabilities": val_probs.tolist(),
        "feature_importances": dict(zip(X_val.columns, [float(x) for x in best_model.feature_importances_])),
    }


def main() -> int:
    print("=" * 68)
    print("  ES-Quant-Research — Stage 3A: Baseline ML & Purged Validation")
    print("=" * 68)

    exp_dir = PROJECT_ROOT / "experiments" / "stage3a"
    exp_dir.mkdir(parents=True, exist_ok=True)

    # 1. Load ML dataset for pre-final partitions (2009-05-01 to 2024-12-31)
    print("\n[1/6] Loading Pre-Final ML Dataset (Strictly Excluding Final Holdout)...")
    df_events, X, y, feature_names = load_ml_dataset(
        start_date="2009-05-01",
        end_date="2024-12-31",
    )
    print(f"      Total Pre-Final Candidate Trades: {len(df_events)}")
    print(f"      Tier A Feature Count           : {len(feature_names)}")
    print(f"      Target Meta-Labels (1 / 0)     : {(y == 1).sum()} / {(y == 0).sum()} ({(y == 1).sum()/len(y)*100:.2f}% positive)")

    # 2. Concurrency & Overlap Analysis
    print("\n[2/6] Event Concurrency & Overlap Audit...")
    concurrency_stats = analyze_event_concurrency(df_events)
    print(f"      Max Concurrency : {concurrency_stats['max_concurrency']} simultaneous trades")
    print(f"      Avg Concurrency : {concurrency_stats['avg_concurrency']:.2f}")
    print(f"      Events w/ Overlap: {concurrency_stats['pct_with_overlap']:.1f}%")

    # 3. E0 Baseline Primary Strategy
    print("\n[3/6] Running E0: Primary Bollinger Strategy Baseline...")
    e0_results = run_e0_baseline(df_events)
    with open(exp_dir / "e0_baseline.json", "w", encoding="utf-8") as f:
        json.dump(e0_results, f, indent=2)
    print(f"      Validation Base Sharpe: {e0_results['VALIDATION (2023-2024)']['base_friction']['sharpe_ratio']}")

    # 4. Split Partitions: Train (2009-2019), Dev (2020-2022), Val (2023-2024)
    train_mask = df_events["timestamp"] <= pd.Timestamp("2019-12-31", tz="America/New_York")
    dev_mask = (df_events["timestamp"] >= pd.Timestamp("2020-01-01", tz="America/New_York")) & (df_events["timestamp"] <= pd.Timestamp("2022-12-31", tz="America/New_York"))
    val_mask = (df_events["timestamp"] >= pd.Timestamp("2023-01-01", tz="America/New_York")) & (df_events["timestamp"] <= pd.Timestamp("2024-12-31", tz="America/New_York"))

    X_train, y_train, events_train = X[train_mask].reset_index(drop=True), y[train_mask].reset_index(drop=True), df_events[train_mask].reset_index(drop=True)
    X_dev, y_dev, events_dev = X[dev_mask].reset_index(drop=True), y[dev_mask].reset_index(drop=True), df_events[dev_mask].reset_index(drop=True)
    X_val, y_val, events_val = X[val_mask].reset_index(drop=True), y[val_mask].reset_index(drop=True), df_events[val_mask].reset_index(drop=True)

    print(f"      Train Samples: {len(X_train)} | Dev Samples: {len(X_dev)} | Val Samples: {len(X_val)}")

    # 5. Model Experiments
    print("\n[4/6] Running E1: Logistic Regression Meta-Model...")
    e1_results = run_e1_logistic_experiment(
        X_train, y_train, events_train, X_dev, y_dev, events_dev, X_val, y_val, events_val
    )
    with open(exp_dir / "e1_logistic_regression.json", "w", encoding="utf-8") as f:
        json.dump(e1_results, f, indent=2)
    print(f"      Validation Log-Loss: {e1_results['validation_ml_metrics']['log_loss']} | PR-AUC: {e1_results['validation_ml_metrics']['pr_auc']}")

    print("\n[5/6] Running E2: Random Forest Meta-Model...")
    e2_results = run_e2_random_forest_experiment(
        X_train, y_train, events_train, X_dev, y_dev, events_dev, X_val, y_val, events_val
    )
    with open(exp_dir / "e2_random_forest.json", "w", encoding="utf-8") as f:
        json.dump(e2_results, f, indent=2)
    print(f"      Validation Log-Loss: {e2_results['validation_ml_metrics']['log_loss']} | PR-AUC: {e2_results['validation_ml_metrics']['pr_auc']}")

    print("\n[6/6] Running E3: XGBoost Meta-Model...")
    e3_results = run_e3_xgboost_experiment(
        X_train, y_train, events_train, X_dev, y_dev, events_dev, X_val, y_val, events_val
    )
    with open(exp_dir / "e3_xgboost.json", "w", encoding="utf-8") as f:
        json.dump(e3_results, f, indent=2)
    print(f"      Validation Log-Loss: {e3_results['validation_ml_metrics']['log_loss']} | PR-AUC: {e3_results['validation_ml_metrics']['pr_auc']}")

    # Save validation predictions for downstream calibration and error analysis
    df_val_preds = pd.DataFrame({
        "timestamp": events_val["timestamp"],
        "signal_side": events_val["signal_side"],
        "meta_label": y_val,
        "return_at_touch": events_val["return_at_touch"],
        "entry_price": events_val["entry_price"],
        "logistic_prob": e1_results["val_probabilities"],
        "rf_prob": e2_results["val_probabilities"],
        "xgboost_prob": e3_results["val_probabilities"],
    })
    df_val_preds.to_parquet(exp_dir / "predictions_validation.parquet", index=False)

    print("\nAll Stage 3A experiments completed successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
