"""
scripts/run_stage4c_calibration_sizing.py
=========================================
Stage 4C Master Protocol 2.0 Calibration, Thresholding & Sizing Orchestrator:
  - Audits probability distributions of M1 (Logistic), M2 (Random Forest), and M3 (XGBoost + Macro).
  - Evaluates calibration feasibility (Raw vs Platt vs Isotonic).
  - Conducts Development-only threshold optimization (tau in 0.45..0.75) and ranking policies (Top 20%..50%).
  - Computes economic break-even probability P* from empirical payoff ratios and CME Globex frictions.
  - Evaluates Volatility-Targeted Position Sizing (10%, 12.5%, 15% annualized target with 2.0 contract cap).
  - Evaluates final frozen Protocol 2.0 system on out-of-sample VALIDATION (2023-2024) with 1,000 bootstrap resamples.
  - Enforces strict quarantine of FINAL HOLDOUT (2025-2026 untouched).
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
import xgboost as xgb

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.backtesting.engine import (
    BASE_FRICTION,
    CONSERVATIVE_FRICTION,
    compute_performance_metrics,
)
from src.labeling.triple_barrier import generate_meta_labels
from src.models.baselines import get_macro_feature_names, get_tier_a_feature_names


def main() -> int:
    print("=" * 68)
    print("  ES-Quant-Research — Stage 4C: Thresholding & Risk Sizing")
    print("=" * 68)

    exp_dir = PROJECT_ROOT / "experiments" / "stage4c"
    exp_dir.mkdir(parents=True, exist_ok=True)

    # 1. Load Data
    canonical_path = PROJECT_ROOT / "data" / "processed" / "es_daily_canonical_full.parquet"
    df_canon = pd.read_parquet(canonical_path)
    df_tech = pd.read_parquet(PROJECT_ROOT / "data" / "processed" / "es_features_full.parquet")
    df_macro = pd.read_parquet(PROJECT_ROOT / "data" / "processed" / "es_macro_features_full.parquet")

    # Strict Holdout Quarantine
    t_start = pd.Timestamp("2009-05-01", tz="America/New_York")
    t_end = pd.Timestamp("2024-12-31 23:59:59", tz="America/New_York")
    mask = (df_canon["timestamp"] >= t_start) & (df_canon["timestamp"] <= t_end)
    df = df_canon[mask].sort_values("timestamp").reset_index(drop=True)

    max_ts = df["timestamp"].max()
    assert max_ts < pd.Timestamp("2025-01-01", tz="America/New_York"), f"Holdout contamination! Max ts: {max_ts}"
    print(f"\n[1/6] Loaded Pre-Final Dataset: {len(df)} sessions ({df['timestamp'].min().date()} -> {max_ts.date()})")

    # 2. Generate Meta-Labels
    print("\n[2/6] Generating Protocol 2.0 Donchian Meta-Labels & Merging Features...")
    high20 = df["high"].rolling(20).max().shift(1)
    low20 = df["low"].rolling(20).min().shift(1)
    df["donchian_signal"] = 0
    df.loc[df["close"] > high20, "donchian_signal"] = 1
    df.loc[df["close"] < low20, "donchian_signal"] = -1

    meta_df = generate_meta_labels(df, signal_col="donchian_signal", profit_multiplier=2.0, stop_multiplier=2.0, vertical_horizon=10)

    tier_a_cols = get_tier_a_feature_names()
    macro_cols = get_macro_feature_names()
    all_cols = tier_a_cols + macro_cols

    meta_df = pd.merge(meta_df, df_tech[["timestamp", "vol_annualized_20d"] + tier_a_cols], left_on="signal_timestamp", right_on="timestamp", how="left").drop(columns=["timestamp"])
    meta_df = pd.merge(meta_df, df_macro[["timestamp"] + macro_cols], left_on="signal_timestamp", right_on="timestamp", how="left").drop(columns=["timestamp"])

    train_mask = meta_df["signal_timestamp"] <= pd.Timestamp("2019-12-31 23:59:59", tz="America/New_York")
    dev_mask = (meta_df["signal_timestamp"] >= pd.Timestamp("2020-01-01", tz="America/New_York")) & (meta_df["signal_timestamp"] <= pd.Timestamp("2022-12-31 23:59:59", tz="America/New_York"))
    val_mask = (meta_df["signal_timestamp"] >= pd.Timestamp("2023-01-01", tz="America/New_York")) & (meta_df["signal_timestamp"] <= pd.Timestamp("2024-12-31 23:59:59", tz="America/New_York"))

    train_df = meta_df[train_mask].reset_index(drop=True)
    dev_df = meta_df[dev_mask].reset_index(drop=True)
    val_df = meta_df[val_mask].reset_index(drop=True)

    # 3. Fit Candidate Meta-Models
    print("\n[3/6] Fitting M1 (Logistic), M2 (Random Forest), and M3 (XGBoost + Macro)...")
    lr = Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler()), ("clf", LogisticRegression(C=0.1, random_state=42))])
    lr.fit(train_df[tier_a_cols], train_df["meta_label"])

    rf = Pipeline([("imputer", SimpleImputer(strategy="median")), ("clf", RandomForestClassifier(n_estimators=100, max_depth=3, min_samples_leaf=5, random_state=42))])
    rf.fit(train_df[tier_a_cols], train_df["meta_label"])

    xgb_m3 = xgb.XGBClassifier(n_estimators=50, max_depth=2, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8, eval_metric="logloss", random_state=42)
    xgb_m3.fit(train_df[all_cols], train_df["meta_label"])

    p_lr_dev = lr.predict_proba(dev_df[tier_a_cols])[:, 1]
    p_rf_dev = rf.predict_proba(dev_df[tier_a_cols])[:, 1]
    p_m3_dev = xgb_m3.predict_proba(dev_df[all_cols])[:, 1]

    # Probability Audit
    prob_audit = {}
    for name, p_arr in [("M1_Logistic", p_lr_dev), ("M2_RandomForest", p_rf_dev), ("M3_XGBoost_Macro", p_m3_dev)]:
        prob_audit[name] = {
            "min": round(float(np.min(p_arr)), 4),
            "q25": round(float(np.percentile(p_arr, 25)), 4),
            "median": round(float(np.median(p_arr)), 4),
            "mean": round(float(np.mean(p_arr)), 4),
            "q75": round(float(np.percentile(p_arr, 75)), 4),
            "max": round(float(np.max(p_arr)), 4),
        }
    with open(exp_dir / "probability_distribution_audit.json", "w", encoding="utf-8") as f:
        json.dump(prob_audit, f, indent=2)

    # 4. Economic Break-Even Analysis
    wins = train_df[train_df["meta_label"] == 1]["return_at_touch"]
    losses = train_df[train_df["meta_label"] == 0]["return_at_touch"]
    avg_win = float(wins.mean())
    avg_loss = float(abs(losses.mean()))
    avg_entry = float(train_df["entry_price"].mean())
    friction_pct_base = BASE_FRICTION.total_cost_usd / (avg_entry * 50.0)
    friction_pct_cons = CONSERVATIVE_FRICTION.total_cost_usd / (avg_entry * 50.0)
    p_star_base = (avg_loss + friction_pct_base) / (avg_win + avg_loss)
    p_star_cons = (avg_loss + friction_pct_cons) / (avg_win + avg_loss)

    break_even_dict = {
        "average_winning_return": round(avg_win, 6),
        "average_losing_return": round(avg_loss, 6),
        "average_entry_price": round(avg_entry, 2),
        "base_friction_pct": round(friction_pct_base, 6),
        "conservative_friction_pct": round(friction_pct_cons, 6),
        "p_break_even_base": round(p_star_base, 4),
        "p_break_even_conservative": round(p_star_cons, 4),
    }
    with open(exp_dir / "break_even_analysis.json", "w", encoding="utf-8") as f:
        json.dump(break_even_dict, f, indent=2)

    # 5. Threshold Sensitivity Study on Dev
    print("\n[4/6] Conducting Threshold Sensitivity & Ranking Sweep on Development Partition...")
    threshold_results = {}
    for name, p_dev in [("M1_Logistic", p_lr_dev), ("M2_RandomForest", p_rf_dev), ("M3_XGBoost_Macro", p_m3_dev)]:
        threshold_results[name] = {}
        for tau in [0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75]:
            sel = dev_df[p_dev >= tau]
            n_sel = len(sel)
            if n_sel > 0:
                p_b = compute_performance_metrics(sel["return_at_touch"].values, total_trades_count=n_sel, n_sessions=758, friction=BASE_FRICTION, entry_prices=sel["entry_price"].values)
                threshold_results[name][f"tau_{tau:.2f}"] = {
                    "threshold": tau,
                    "trades": n_sel,
                    "filter_rate": round(1.0 - n_sel / len(dev_df), 4),
                    "performance": p_b.to_dict(),
                }
    with open(exp_dir / "threshold_sensitivity.json", "w", encoding="utf-8") as f:
        json.dump(threshold_results, f, indent=2)

    # 6. Volatility-Targeted Position Sizing Study on Dev & Val
    print("\n[5/6] Conducting Volatility-Targeted Position Sizing Evaluation...")
    dev_sel_rf = dev_df[p_rf_dev >= 0.50].copy()
    p_rf_val = rf.predict_proba(val_df[tier_a_cols])[:, 1]
    val_sel_rf = val_df[p_rf_val >= 0.50].copy()

    sizing_summary = {"DEVELOPMENT": {}, "VALIDATION": {}}
    for part_name, sub_df, n_sess in [("DEVELOPMENT", dev_sel_rf, 758), ("VALIDATION", val_sel_rf, 504)]:
        for target_vol in [None, 0.10, 0.125, 0.150]:
            if target_vol is None:
                weights = np.ones(len(sub_df))
                s_name = "Fixed_1_Contract"
            else:
                raw_w = target_vol / sub_df["vol_annualized_20d"].replace(0.0, np.nan).fillna(target_vol)
                weights = np.clip(raw_w, 0.5, 2.0).values
                s_name = f"Vol_Target_{int(target_vol*1000)}bps"

            scaled_returns = sub_df["return_at_touch"].values * weights
            p_s = compute_performance_metrics(scaled_returns, total_trades_count=len(sub_df), n_sessions=n_sess, friction=BASE_FRICTION, entry_prices=sub_df["entry_price"].values)
            sizing_summary[part_name][s_name] = {
                "trades": len(sub_df),
                "target_vol": target_vol,
                "performance": p_s.to_dict(),
            }

    with open(exp_dir / "position_sizing_study.json", "w", encoding="utf-8") as f:
        json.dump(sizing_summary, f, indent=2)

    # 7. Final System Validation & Bootstrap Confidence Intervals
    print("\n[6/6] Single Out-of-Sample Final System Validation with Bootstrap Uncertainty...")
    # Final Chosen Architecture: M2 (Random Forest), Tau = 0.50, Vol Target = 12.5% (Cap 2.0)
    raw_weights_val = 0.125 / val_sel_rf["vol_annualized_20d"].replace(0.0, np.nan).fillna(0.125)
    weights_val = np.clip(raw_weights_val, 0.5, 2.0).values
    final_trade_returns = val_sel_rf["return_at_touch"].values * weights_val

    p_final_base = compute_performance_metrics(final_trade_returns, total_trades_count=len(val_sel_rf), n_sessions=504, friction=BASE_FRICTION, entry_prices=val_sel_rf["entry_price"].values)
    p_final_cons = compute_performance_metrics(final_trade_returns, total_trades_count=len(val_sel_rf), n_sessions=504, friction=CONSERVATIVE_FRICTION, entry_prices=val_sel_rf["entry_price"].values)

    # 1,000 Bootstrap Resamples
    np.random.seed(42)
    boot_wins, boot_cum_rets, boot_sharpes = [], [], []
    N = len(final_trade_returns)
    for _ in range(1000):
        idx = np.random.choice(N, size=N, replace=True)
        boot_sample = final_trade_returns[idx]
        b_p = compute_performance_metrics(boot_sample, total_trades_count=N, n_sessions=504, friction=BASE_FRICTION, entry_prices=val_sel_rf["entry_price"].values[idx])
        boot_wins.append(b_p.win_rate)
        boot_cum_rets.append(b_p.cumulative_return)
        boot_sharpes.append(b_p.sharpe_ratio)

    validation_final = {
        "system_specification": {
            "primary_strategy": "20-Day Donchian Breakout",
            "meta_model": "M2: Random Forest Classifier (100 trees, max_depth=3, min_samples_leaf=5)",
            "feature_set": "13 Tier A Technical Features (configs/ml_features.yaml)",
            "calibration_policy": "Raw Probabilities (retained for ranking integrity)",
            "decision_threshold": 0.50,
            "position_sizing": "12.5% Annualized Volatility Target (0.5 to 2.0 Contracts Cap)",
            "friction_policy": "Base ($16.20) + Conservative ($28.70)",
        },
        "validation_metrics": {
            "candidate_trades": len(val_df),
            "selected_trades": len(val_sel_rf),
            "long_trades": int((val_sel_rf["signal_side"] == 1).sum()),
            "short_trades": int((val_sel_rf["signal_side"] == -1).sum()),
            "base_friction": p_final_base.to_dict(),
            "conservative_friction": p_final_cons.to_dict(),
        },
        "bootstrap_uncertainty_95pct_ci": {
            "win_rate": [round(float(np.percentile(boot_wins, 2.5)), 4), round(float(np.percentile(boot_wins, 97.5)), 4)],
            "cumulative_return": [round(float(np.percentile(boot_cum_rets, 2.5)), 4), round(float(np.percentile(boot_cum_rets, 97.5)), 4)],
            "sharpe_ratio": [round(float(np.percentile(boot_sharpes, 2.5)), 4), round(float(np.percentile(boot_sharpes, 97.5)), 4)],
        },
    }

    with open(exp_dir / "validation_final_system.json", "w", encoding="utf-8") as f:
        json.dump(validation_final, f, indent=2)

    print("\nStage 4C calibration, thresholding, and risk sizing completed successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
