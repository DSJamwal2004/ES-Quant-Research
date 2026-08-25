"""
scripts/run_stage3c_experiments.py
==================================
Stage 3C Multimodal Experiment Orchestrator:
  - E3: Technical Tier-A baseline (13 features)
  - E4: Technical Tier-A + ALFRED Macro (23 features)
  - E5: Technical Tier-A + FinBERT News Sentiment (19 features)
  - E6: Full Multimodal: Technical + Macro + News (29 features)
  - Feature ablation, development threshold calibration, validation evaluation
  - Strict quarantine of Final Holdout (2025-2026 untouched)
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

import numpy as np
import pandas as pd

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
    create_xgboost,
    load_multimodal_dataset,
)


def run_experiment_pipeline(
    exp_id: str,
    feature_set_name: str,
    df_events: pd.DataFrame,
    X: pd.DataFrame,
    y: pd.Series,
    feature_names: list[str],
) -> dict[str, Any]:
    """Train on Train (2009-2019), select threshold on Dev (2020-2022), evaluate on Val (2023-2024)."""
    train_mask = df_events["timestamp"] <= pd.Timestamp("2019-12-31", tz="America/New_York")
    dev_mask = (df_events["timestamp"] >= pd.Timestamp("2020-01-01", tz="America/New_York")) & (df_events["timestamp"] <= pd.Timestamp("2022-12-31", tz="America/New_York"))
    val_mask = (df_events["timestamp"] >= pd.Timestamp("2023-01-01", tz="America/New_York")) & (df_events["timestamp"] <= pd.Timestamp("2024-12-31", tz="America/New_York"))

    X_train, y_train = X[train_mask].reset_index(drop=True), y[train_mask].reset_index(drop=True)
    X_dev, y_dev = X[dev_mask].reset_index(drop=True), y[dev_mask].reset_index(drop=True)
    X_val, y_val = X[val_mask].reset_index(drop=True), y[val_mask].reset_index(drop=True)

    events_train = df_events[train_mask].reset_index(drop=True)
    events_dev = df_events[dev_mask].reset_index(drop=True)
    events_val = df_events[val_mask].reset_index(drop=True)

    # 1. Train on Train, predict on Dev
    model_dev = create_xgboost(max_depth=2, learning_rate=0.03, n_estimators=50, random_state=42)
    model_dev.fit(X_train, y_train)
    dev_probs = model_dev.predict_proba(X_dev)[:, 1]
    dev_ml_metrics = compute_ml_metrics(y_dev, dev_probs, threshold=0.045)

    # Find optimal dev threshold from candidates
    best_dev_tau = 0.045
    best_dev_sharpe = -float("inf")
    dev_grid = {}
    for tau in [0.030, 0.035, 0.040, 0.045, 0.050]:
        sub = events_dev[dev_probs >= tau]
        if len(sub) >= 5:
            p = compute_performance_metrics(sub["return_at_touch"].values, total_trades_count=len(events_dev), n_sessions=758, friction=BASE_FRICTION, entry_prices=sub["entry_price"].values)
            dev_grid[f"tau_{tau:.3f}"] = p.to_dict()
            if p.sharpe_ratio > best_dev_sharpe:
                best_dev_sharpe = p.sharpe_ratio
                best_dev_tau = tau

    # 2. Retrain on Train+Dev (2009-2022), evaluate on Validation (2023-2024)
    X_tr_dev = pd.concat([X_train, X_dev], axis=0).reset_index(drop=True)
    y_tr_dev = pd.concat([y_train, y_dev], axis=0).reset_index(drop=True)

    model_full = create_xgboost(max_depth=2, learning_rate=0.03, n_estimators=50, random_state=42)
    model_full.fit(X_tr_dev, y_tr_dev)

    val_probs = model_full.predict_proba(X_val)[:, 1]
    val_ml_metrics = compute_ml_metrics(y_val, val_probs, threshold=best_dev_tau)

    # Economic backtest on Validation using best dev threshold
    sub_val = events_val[val_probs >= best_dev_tau].reset_index(drop=True)
    val_econ_base = compute_performance_metrics(
        sub_val["return_at_touch"].values, total_trades_count=len(events_val), n_sessions=504, friction=BASE_FRICTION, entry_prices=sub_val["entry_price"].values
    )
    val_econ_cons = compute_performance_metrics(
        sub_val["return_at_touch"].values, total_trades_count=len(events_val), n_sessions=504, friction=CONSERVATIVE_FRICTION, entry_prices=sub_val["entry_price"].values
    )

    # Top 20% ranking backtest
    q80 = float(np.percentile(val_probs, 80))
    sub_top20 = events_val[val_probs >= q80].reset_index(drop=True)
    val_econ_top20 = compute_performance_metrics(
        sub_top20["return_at_touch"].values, total_trades_count=len(events_val), n_sessions=504, friction=BASE_FRICTION, entry_prices=sub_top20["entry_price"].values
    )

    # Feature importances
    importances = dict(zip(feature_names, [float(x) for x in model_full.feature_importances_]))
    sorted_importances = dict(sorted(importances.items(), key=lambda item: item[1], reverse=True))

    return {
        "experiment_id": exp_id,
        "feature_set": feature_set_name,
        "feature_count": len(feature_names),
        "selected_dev_threshold": best_dev_tau,
        "dev_threshold_grid": dev_grid,
        "validation_ml_metrics": val_ml_metrics.to_dict(),
        "validation_economic_base": val_econ_base.to_dict(),
        "validation_economic_cons": val_econ_cons.to_dict(),
        "validation_economic_top20": val_econ_top20.to_dict(),
        "feature_importances": sorted_importances,
        "val_probabilities": val_probs.tolist(),
    }


def main() -> int:
    print("=" * 68)
    print("  ES-Quant-Research — Stage 3C: Multimodal ML & Feature Ablation")
    print("=" * 68)

    exp_dir = PROJECT_ROOT / "experiments" / "stage3c"
    exp_dir.mkdir(parents=True, exist_ok=True)

    experiments = [
        ("E3", "Technical_TierA"),
        ("E4", "Technical_plus_Macro"),
        ("E5", "Technical_plus_News"),
        ("E6", "Multimodal_Full"),
    ]

    all_results = {}
    val_predictions = None

    for exp_id, feat_name in experiments:
        print(f"\n[{exp_id}] Running {feat_name} Experiment Pipeline...")
        df_events, X, y, feature_names = load_multimodal_dataset(
            experiment_type=exp_id,
            start_date="2009-05-01",
            end_date="2024-12-31",
        )
        print(f"     Features ({len(feature_names)} cols): {feature_names[:3]} ... {feature_names[-3:]}")

        res = run_experiment_pipeline(exp_id, feat_name, df_events, X, y, feature_names)
        all_results[exp_id] = res

        with open(exp_dir / f"{exp_id.lower()}_{feat_name.lower()}.json", "w", encoding="utf-8") as f:
            json.dump(res, f, indent=2)

        val_ml = res["validation_ml_metrics"]
        val_ec = res["validation_economic_base"]
        print(f"     Val Log-Loss: {val_ml['log_loss']:.4f} | PR-AUC: {val_ml['pr_auc']:.4f} | ROC-AUC: {val_ml['roc_auc']:.4f}")
        print(f"     Val Trades: {val_ec['trades_taken']} | WinRate: {val_ec['win_rate']*100:.2f}% | CumReturn: {val_ec['cumulative_return']*100:.2f}% | Sharpe: {val_ec['sharpe_ratio']:.3f} | MaxDD: {val_ec['max_drawdown']*100:.2f}%")

        if val_predictions is None:
            val_mask = (df_events["timestamp"] >= pd.Timestamp("2023-01-01", tz="America/New_York")) & (df_events["timestamp"] <= pd.Timestamp("2024-12-31", tz="America/New_York"))
            val_events = df_events[val_mask].reset_index(drop=True)
            val_predictions = val_events[["timestamp", "signal_side", "meta_label", "entry_price", "return_at_touch"]].copy()

        val_predictions[f"prob_{exp_id.lower()}"] = res["val_probabilities"]

    val_predictions.to_parquet(exp_dir / "predictions_validation_stage3c.parquet", index=False)

    # Save Ablation Summary
    ablation_summary = {
        "protocol_version": "1.0.0",
        "evaluation_period": "Validation (2023-01-01 to 2024-12-31)",
        "candidate_trades_count": len(val_predictions),
        "comparison": {
            exp_id: {
                "features": all_results[exp_id]["feature_set"],
                "n_features": all_results[exp_id]["feature_count"],
                "log_loss": all_results[exp_id]["validation_ml_metrics"]["log_loss"],
                "brier_score": all_results[exp_id]["validation_ml_metrics"]["brier_score"],
                "pr_auc": all_results[exp_id]["validation_ml_metrics"]["pr_auc"],
                "roc_auc": all_results[exp_id]["validation_ml_metrics"]["roc_auc"],
                "trades_taken": all_results[exp_id]["validation_economic_base"]["trades_taken"],
                "win_rate": all_results[exp_id]["validation_economic_base"]["win_rate"],
                "cumulative_return": all_results[exp_id]["validation_economic_base"]["cumulative_return"],
                "sharpe_ratio": all_results[exp_id]["validation_economic_base"]["sharpe_ratio"],
                "max_drawdown": all_results[exp_id]["validation_economic_base"]["max_drawdown"],
            }
            for exp_id in ["E3", "E4", "E5", "E6"]
        },
    }
    with open(exp_dir / "ablation_summary.json", "w", encoding="utf-8") as f:
        json.dump(ablation_summary, f, indent=2)

    print("\nStage 3C multimodal experiments completed successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
