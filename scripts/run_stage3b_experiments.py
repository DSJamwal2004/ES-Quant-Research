"""
scripts/run_stage3b_experiments.py
==================================
Stage 3B Master Experiment Orchestrator:
  - XGBoost predicted probability distribution audit
  - Calibration evaluation (Raw vs Platt vs Isotonic)
  - Theoretical & empirical economic break-even probability derivation
  - Development-only threshold & percentile ranking study
  - Frozen out-of-sample evaluation on Validation (2023-2024)
  - 95% bootstrap uncertainty confidence intervals
  - Strict quarantine of Final Holdout (2025-2026 untouched)
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV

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
    load_ml_dataset,
)


def audit_probabilities(
    train_probs: np.ndarray, y_train: pd.Series,
    dev_probs: np.ndarray, y_dev: pd.Series,
    val_probs: np.ndarray, y_val: pd.Series,
) -> dict[str, Any]:
    """Calculate distribution and separation metrics for raw probabilities."""
    res = {}
    for name, p_arr, y_arr in [("train", train_probs, y_train), ("dev", dev_probs, y_dev), ("validation", val_probs, y_val)]:
        q = np.quantile(p_arr, [0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95])
        res[name] = {
            "n_samples": len(p_arr),
            "positive_count": int(np.sum(y_arr)),
            "true_base_rate": float(np.mean(y_arr)),
            "min": float(np.min(p_arr)),
            "max": float(np.max(p_arr)),
            "mean": float(np.mean(p_arr)),
            "std": float(np.std(p_arr)),
            "median": float(np.median(p_arr)),
            "quantiles": {
                "q05": float(q[0]), "q10": float(q[1]), "q25": float(q[2]),
                "q50": float(q[3]), "q75": float(q[4]), "q90": float(q[5]), "q95": float(q[6]),
            },
            "mean_prob_positives": float(np.mean(p_arr[y_arr == 1])) if np.sum(y_arr) > 0 else 0.0,
            "mean_prob_negatives": float(np.mean(p_arr[y_arr == 0])) if np.sum(y_arr == 0) > 0 else 0.0,
        }
    return res


def compute_economic_breakeven(df_tr_dev: pd.DataFrame) -> dict[str, Any]:
    """Derive the theoretical break-even probability P*."""
    wins = df_tr_dev[df_tr_dev["meta_label"] == 1]["return_at_touch"].values
    losses = df_tr_dev[df_tr_dev["meta_label"] == 0]["return_at_touch"].values

    r_win = float(np.mean(wins))
    r_loss = float(np.mean(losses))
    avg_entry = float(np.mean(df_tr_dev["entry_price"]))

    cost_base = float(BASE_FRICTION.total_cost_points / avg_entry)
    cost_cons = float(CONSERVATIVE_FRICTION.total_cost_points / avg_entry)

    p_star_base = (abs(r_loss) + cost_base) / (r_win + abs(r_loss))
    p_star_cons = (abs(r_loss) + cost_cons) / (r_win + abs(r_loss))

    return {
        "n_wins": len(wins),
        "n_losses": len(losses),
        "avg_win_gross_return": r_win,
        "avg_win_gross_return_bps": r_win * 10000,
        "avg_loss_gross_return": r_loss,
        "avg_loss_gross_return_bps": r_loss * 10000,
        "payoff_ratio": r_win / abs(r_loss),
        "avg_entry_price": avg_entry,
        "base_friction_drag_bps": cost_base * 10000,
        "conservative_friction_drag_bps": cost_cons * 10000,
        "breakeven_probability_base_friction": float(p_star_base),
        "breakeven_probability_conservative_friction": float(p_star_cons),
    }


def main() -> int:
    print("=" * 68)
    print("  ES-Quant-Research — Stage 3B: Probability Calibration & Thresholds")
    print("=" * 68)

    exp_dir = PROJECT_ROOT / "experiments" / "stage3b"
    exp_dir.mkdir(parents=True, exist_ok=True)

    # 1. Load ML dataset (strictly pre-final: 2009 to 2024)
    print("\n[1/6] Loading Pre-Final Dataset (Holdout strictly quarantined)...")
    df_events, X, y, feats = load_ml_dataset(start_date="2009-05-01", end_date="2024-12-31")

    # Double check holdout isolation
    max_ts = df_events["timestamp"].max()
    assert max_ts < pd.Timestamp("2025-01-01", tz="America/New_York"), f"Holdout contamination detected! Max ts: {max_ts}"
    print(f"      Verified max timestamp: {max_ts.date()} (< 2025-01-01)")

    train_mask = df_events["timestamp"] <= pd.Timestamp("2019-12-31", tz="America/New_York")
    dev_mask = (df_events["timestamp"] >= pd.Timestamp("2020-01-01", tz="America/New_York")) & (df_events["timestamp"] <= pd.Timestamp("2022-12-31", tz="America/New_York"))
    val_mask = (df_events["timestamp"] >= pd.Timestamp("2023-01-01", tz="America/New_York")) & (df_events["timestamp"] <= pd.Timestamp("2024-12-31", tz="America/New_York"))

    X_train, y_train = X[train_mask].reset_index(drop=True), y[train_mask].reset_index(drop=True)
    X_dev, y_dev = X[dev_mask].reset_index(drop=True), y[dev_mask].reset_index(drop=True)
    X_val, y_val = X[val_mask].reset_index(drop=True), y[val_mask].reset_index(drop=True)

    events_train = df_events[train_mask].reset_index(drop=True)
    events_dev = df_events[dev_mask].reset_index(drop=True)
    events_val = df_events[val_mask].reset_index(drop=True)

    # 2. Fit base model on Train (for dev study) and on Train+Dev (for val assessment)
    print("\n[2/6] Auditing Predicted Probabilities & Calibration...")
    base_xgb_train = create_xgboost(max_depth=2, learning_rate=0.03, n_estimators=50, random_state=42)
    base_xgb_train.fit(X_train, y_train)

    train_probs = base_xgb_train.predict_proba(X_train)[:, 1]
    dev_probs = base_xgb_train.predict_proba(X_dev)[:, 1]

    X_tr_dev = pd.concat([X_train, X_dev], axis=0).reset_index(drop=True)
    y_tr_dev = pd.concat([y_train, y_dev], axis=0).reset_index(drop=True)
    events_tr_dev = pd.concat([events_train, events_dev], axis=0).reset_index(drop=True)

    base_xgb_full = create_xgboost(max_depth=2, learning_rate=0.03, n_estimators=50, random_state=42)
    base_xgb_full.fit(X_tr_dev, y_tr_dev)
    val_probs = base_xgb_full.predict_proba(X_val)[:, 1]

    prob_audit = audit_probabilities(train_probs, y_train, dev_probs, y_dev, val_probs, y_val)
    with open(exp_dir / "probability_audit.json", "w", encoding="utf-8") as f:
        json.dump(prob_audit, f, indent=2)

    # Calibration comparison
    platt = CalibratedClassifierCV(estimator=create_xgboost(max_depth=2, learning_rate=0.03, n_estimators=50, random_state=42), method="sigmoid", cv=3)
    platt.fit(X_train, y_train)
    platt_probs = platt.predict_proba(X_dev)[:, 1]

    iso = CalibratedClassifierCV(estimator=create_xgboost(max_depth=2, learning_rate=0.03, n_estimators=50, random_state=42), method="isotonic", cv=3)
    iso.fit(X_train, y_train)
    iso_probs = iso.predict_proba(X_dev)[:, 1]

    calib_comp = {
        "raw_xgboost": compute_ml_metrics(y_dev, dev_probs).to_dict(),
        "platt_scaling": compute_ml_metrics(y_dev, platt_probs).to_dict(),
        "isotonic_regression": compute_ml_metrics(y_dev, iso_probs).to_dict(),
    }
    with open(exp_dir / "calibration_comparison.json", "w", encoding="utf-8") as f:
        json.dump(calib_comp, f, indent=2)

    # 3. Economic Break-Even Probability
    print("\n[3/6] Computing Economic Break-Even Probability P*...")
    breakeven = compute_economic_breakeven(events_tr_dev)
    with open(exp_dir / "economic_breakeven.json", "w", encoding="utf-8") as f:
        json.dump(breakeven, f, indent=2)
    print(f"      P* (Base Friction):         {breakeven['breakeven_probability_base_friction']:.4f} ({breakeven['breakeven_probability_base_friction']*100:.2f}%)")
    print(f"      P* (Conservative Friction): {breakeven['breakeven_probability_conservative_friction']:.4f} ({breakeven['breakeven_probability_conservative_friction']*100:.2f}%)")

    # 4. Development-Only Threshold & Ranking Study
    print("\n[4/6] Conducting Development-Only Threshold & Percentile Ranking Study...")
    dev_threshold_results = {}
    events_dev["pred_prob"] = dev_probs

    for tau in [0.015, 0.020, 0.025, 0.030, 0.035, 0.040, 0.045, 0.050, 0.055]:
        sub = events_dev[events_dev["pred_prob"] >= tau]
        p_base = compute_performance_metrics(sub["return_at_touch"].values, total_trades_count=len(events_dev), n_sessions=758, friction=BASE_FRICTION, entry_prices=sub["entry_price"].values)
        p_cons = compute_performance_metrics(sub["return_at_touch"].values, total_trades_count=len(events_dev), n_sessions=758, friction=CONSERVATIVE_FRICTION, entry_prices=sub["entry_price"].values)
        dev_threshold_results[f"tau_{tau:.3f}"] = {
            "threshold": tau,
            "trades": len(sub),
            "base_friction": p_base.to_dict(),
            "conservative_friction": p_cons.to_dict(),
        }

    dev_ranking_results = {}
    for pct in [10, 20, 30, 40, 50]:
        q_thresh = float(np.percentile(dev_probs, 100 - pct))
        sub = events_dev[events_dev["pred_prob"] >= q_thresh]
        p_base = compute_performance_metrics(sub["return_at_touch"].values, total_trades_count=len(events_dev), n_sessions=758, friction=BASE_FRICTION, entry_prices=sub["entry_price"].values)
        dev_ranking_results[f"top_{pct}pct"] = {
            "percentile": pct,
            "cutoff_probability": q_thresh,
            "trades": len(sub),
            "base_friction": p_base.to_dict(),
        }

    with open(exp_dir / "threshold_study_dev.json", "w", encoding="utf-8") as f:
        json.dump({"threshold_grid": dev_threshold_results, "ranking_grid": dev_ranking_results}, f, indent=2)

    # 5. Out-of-Sample Validation Assessment
    print("\n[5/6] Assessing Frozen Decision Policies on Validation Set (2023-2024)...")
    events_val["pred_prob"] = val_probs

    # Baseline E0 (All trades)
    e0_val_base = compute_performance_metrics(events_val["return_at_touch"].values, total_trades_count=len(events_val), n_sessions=504, friction=BASE_FRICTION, entry_prices=events_val["entry_price"].values)
    e0_val_cons = compute_performance_metrics(events_val["return_at_touch"].values, total_trades_count=len(events_val), n_sessions=504, friction=CONSERVATIVE_FRICTION, entry_prices=events_val["entry_price"].values)

    # Policy 1: Threshold Tau = 0.045
    sub_tau = events_val[events_val["pred_prob"] >= 0.045].reset_index(drop=True)
    tau_val_base = compute_performance_metrics(sub_tau["return_at_touch"].values, total_trades_count=len(events_val), n_sessions=504, friction=BASE_FRICTION, entry_prices=sub_tau["entry_price"].values)
    tau_val_cons = compute_performance_metrics(sub_tau["return_at_touch"].values, total_trades_count=len(events_val), n_sessions=504, friction=CONSERVATIVE_FRICTION, entry_prices=sub_tau["entry_price"].values)

    # Policy 2: Relative Ranking Top 20%
    q_top20 = float(np.percentile(val_probs, 80))
    sub_top20 = events_val[events_val["pred_prob"] >= q_top20].reset_index(drop=True)
    top20_val_base = compute_performance_metrics(sub_top20["return_at_touch"].values, total_trades_count=len(events_val), n_sessions=504, friction=BASE_FRICTION, entry_prices=sub_top20["entry_price"].values)

    # 6. Bootstrap Uncertainty on Selected Policy (Tau=0.045, N=11)
    print("\n[6/6] Computing 95% Bootstrap Uncertainty Intervals...")
    n_filtered = len(sub_tau)
    rng = np.random.RandomState(42)
    n_boot = 1000
    boot_win, boot_cum, boot_sh = [], [], []

    for _ in range(n_boot):
        idx = rng.choice(n_filtered, size=n_filtered, replace=True)
        sample = sub_tau.iloc[idx]
        p = compute_performance_metrics(sample["return_at_touch"].values, total_trades_count=len(events_val), n_sessions=504, friction=BASE_FRICTION, entry_prices=sample["entry_price"].values)
        boot_win.append(p.win_rate)
        boot_cum.append(p.cumulative_return)
        boot_sh.append(p.sharpe_ratio)

    uncertainty = {
        "policy": "XGBoost_Tau_0.045",
        "sample_size": n_filtered,
        "bootstrap_iterations": n_boot,
        "win_rate": {
            "point_estimate": float(tau_val_base.win_rate),
            "ci_95_lower": float(np.percentile(boot_win, 2.5)),
            "ci_95_upper": float(np.percentile(boot_win, 97.5)),
        },
        "cumulative_return": {
            "point_estimate": float(tau_val_base.cumulative_return),
            "ci_95_lower": float(np.percentile(boot_cum, 2.5)),
            "ci_95_upper": float(np.percentile(boot_cum, 97.5)),
        },
        "sharpe_ratio": {
            "point_estimate": float(tau_val_base.sharpe_ratio),
            "ci_95_lower": float(np.percentile(boot_sh, 2.5)),
            "ci_95_upper": float(np.percentile(boot_sh, 97.5)),
        },
    }

    val_summary = {
        "validation_period": "2023-01-01 to 2024-12-31",
        "total_candidate_trades": len(events_val),
        "e0_baseline_all_trades": {"base": e0_val_base.to_dict(), "conservative": e0_val_cons.to_dict()},
        "xgboost_threshold_0_045": {"base": tau_val_base.to_dict(), "conservative": tau_val_cons.to_dict()},
        "xgboost_top_20pct_ranking": {"cutoff": q_top20, "base": top20_val_base.to_dict()},
        "uncertainty_analysis": uncertainty,
    }
    with open(exp_dir / "validation_results.json", "w", encoding="utf-8") as f:
        json.dump(val_summary, f, indent=2)

    # Save validation prediction table
    events_val_preds = events_val[["timestamp", "signal_side", "meta_label", "entry_price", "return_at_touch", "pred_prob"]].copy()
    events_val_preds["taken_tau_0_045"] = (events_val_preds["pred_prob"] >= 0.045).astype(int)
    events_val_preds["taken_top_20pct"] = (events_val_preds["pred_prob"] >= q_top20).astype(int)
    events_val_preds.to_parquet(exp_dir / "predictions_validation_stage3b.parquet", index=False)

    print("\nStage 3B calibration & threshold experiments completed successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
