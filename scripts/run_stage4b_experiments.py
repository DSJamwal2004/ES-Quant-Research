"""
scripts/run_stage4b_experiments.py
==================================
Stage 4B Master Meta-Labeling & XGBoost Experiment Orchestrator:
  - Generates side-conditioned meta-labels for Protocol 2.0 (20-Day Donchian Breakout).
  - Trains ML meta-models on TRAIN (2009-2019):
      * E4B-0: Primary Donchian Baseline (no ML)
      * E4B-1: Regularized Logistic Regression (13 Tier A technical features)
      * E4B-2: Random Forest (13 Tier A technical features)
      * E4B-3: XGBoost (13 Tier A technical features)
      * E4B-4: XGBoost (13 Tier A technical + 10 ALFRED macro features)
  - Evaluates ML, ranking deciles, LONG/SHORT asymmetry, and error regimes on DEVELOPMENT (2020-2022).
  - Evaluates frozen models on out-of-sample VALIDATION (2023-2024).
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
from sklearn.metrics import (
    brier_score_loss,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)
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
    print("  ES-Quant-Research — Stage 4B: Protocol 2.0 Meta-Labeling")
    print("=" * 68)

    exp_dir = PROJECT_ROOT / "experiments" / "stage4b"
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

    # 2. Generate Protocol 2.0 Meta-Labels
    print("\n[2/6] Generating Protocol 2.0 Donchian Breakout Meta-Labels...")
    high20 = df["high"].rolling(20).max().shift(1)
    low20 = df["low"].rolling(20).min().shift(1)
    df["donchian_signal"] = 0
    df.loc[df["close"] > high20, "donchian_signal"] = 1
    df.loc[df["close"] < low20, "donchian_signal"] = -1

    meta_df = generate_meta_labels(df, signal_col="donchian_signal", profit_multiplier=2.0, stop_multiplier=2.0, vertical_horizon=10)

    tier_a_cols = get_tier_a_feature_names()
    macro_cols = get_macro_feature_names()
    all_cols = tier_a_cols + macro_cols

    meta_df = pd.merge(meta_df, df_tech[["timestamp"] + tier_a_cols], left_on="signal_timestamp", right_on="timestamp", how="left").drop(columns=["timestamp"])
    meta_df = pd.merge(meta_df, df_macro[["timestamp"] + macro_cols], left_on="signal_timestamp", right_on="timestamp", how="left").drop(columns=["timestamp"])

    meta_df["partition"] = "TRAIN"
    meta_df.loc[(meta_df["signal_timestamp"] >= pd.Timestamp("2020-01-01", tz="America/New_York")) & (meta_df["signal_timestamp"] <= pd.Timestamp("2022-12-31 23:59:59", tz="America/New_York")), "partition"] = "DEV"
    meta_df.loc[meta_df["signal_timestamp"] >= pd.Timestamp("2023-01-01", tz="America/New_York"), "partition"] = "VAL"

    # Save meta-label distribution
    distribution_audit = {}
    for part in ["TRAIN", "DEV", "VAL"]:
        sub = meta_df[meta_df["partition"] == part]
        n_tot = len(sub)
        n_long = int((sub["signal_side"] == 1).sum())
        n_short = int((sub["signal_side"] == -1).sum())
        n_succ = int((sub["meta_label"] == 1).sum())
        n_fail = int((sub["meta_label"] == 0).sum())
        succ_rate = n_succ / n_tot if n_tot > 0 else 0
        barrier_counts = {k: int(v) for k, v in sub["barrier_hit"].value_counts().items()}
        distribution_audit[part] = {
            "total_events": n_tot,
            "long_events": n_long,
            "short_events": n_short,
            "success_events": n_succ,
            "failure_events": n_fail,
            "success_rate": round(succ_rate, 4),
            "barrier_counts": barrier_counts,
            "average_holding_bars": round(float(sub["horizon_bars"].mean()), 2) if n_tot > 0 else 0,
            "median_holding_bars": round(float(sub["horizon_bars"].median()), 2) if n_tot > 0 else 0,
        }

    with open(exp_dir / "meta_label_distribution.json", "w", encoding="utf-8") as f:
        json.dump(distribution_audit, f, indent=2)

    # 3. Model Training on TRAIN (2009-2019)
    print("\n[3/6] Fitting Meta-Models on TRAIN Partition (2009-2019)...")
    train_df = meta_df[meta_df["partition"] == "TRAIN"].reset_index(drop=True)
    dev_df = meta_df[meta_df["partition"] == "DEV"].reset_index(drop=True)
    val_df = meta_df[meta_df["partition"] == "VAL"].reset_index(drop=True)

    # E4B-1: Logistic Regression
    lr = Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler()), ("clf", LogisticRegression(C=0.1, random_state=42))])
    lr.fit(train_df[tier_a_cols], train_df["meta_label"])

    # E4B-2: Random Forest
    rf = Pipeline([("imputer", SimpleImputer(strategy="median")), ("clf", RandomForestClassifier(n_estimators=100, max_depth=3, min_samples_leaf=5, random_state=42))])
    rf.fit(train_df[tier_a_cols], train_df["meta_label"])

    # E4B-3: XGBoost (Tech)
    xgb_tech = xgb.XGBClassifier(n_estimators=50, max_depth=2, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8, eval_metric="logloss", random_state=42)
    xgb_tech.fit(train_df[tier_a_cols], train_df["meta_label"])

    # E4B-4: XGBoost (Tech + Macro)
    xgb_macro = xgb.XGBClassifier(n_estimators=50, max_depth=2, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8, eval_metric="logloss", random_state=42)
    xgb_macro.fit(train_df[all_cols], train_df["meta_label"])

    # 4. Evaluation on DEVELOPMENT (2020-2022)
    print("\n[4/6] Evaluating Models & Ranking Deciles on DEVELOPMENT Partition (2020-2022)...")
    p_lr_dev = lr.predict_proba(dev_df[tier_a_cols])[:, 1]
    p_rf_dev = rf.predict_proba(dev_df[tier_a_cols])[:, 1]
    p_xgb_tech_dev = xgb_tech.predict_proba(dev_df[tier_a_cols])[:, 1]
    p_xgb_macro_dev = xgb_macro.predict_proba(dev_df[all_cols])[:, 1]

    dev_models = [
        ("E4B-0_Donchian_Baseline", np.ones(len(dev_df))),
        ("E4B-1_Logistic_Regression", p_lr_dev),
        ("E4B-2_Random_Forest", p_rf_dev),
        ("E4B-3_XGBoost_Technical", p_xgb_tech_dev),
        ("E4B-4_XGBoost_Tech_Macro", p_xgb_macro_dev),
    ]

    dev_results = {}
    for name, probs in dev_models:
        if "Baseline" in name:
            ml_dict = {"log_loss": None, "brier_score": None, "roc_auc": None, "f1": None}
            selected_mask = np.ones(len(dev_df), dtype=bool)
        else:
            loss = float(log_loss(dev_df["meta_label"], probs))
            brier = float(brier_score_loss(dev_df["meta_label"], probs))
            auc = float(roc_auc_score(dev_df["meta_label"], probs))
            f1 = float(f1_score(dev_df["meta_label"], (probs >= 0.50).astype(int), zero_division=0))
            ml_dict = {"log_loss": round(loss, 4), "brier_score": round(brier, 4), "roc_auc": round(auc, 4), "f1": round(f1, 4)}
            selected_mask = probs >= 0.50

        sel_sub = dev_df[selected_mask]
        n_sel = len(sel_sub)
        p_base = compute_performance_metrics(sel_sub["return_at_touch"].values, total_trades_count=n_sel, n_sessions=758, friction=BASE_FRICTION, entry_prices=sel_sub["entry_price"].values)
        p_cons = compute_performance_metrics(sel_sub["return_at_touch"].values, total_trades_count=n_sel, n_sessions=758, friction=CONSERVATIVE_FRICTION, entry_prices=sel_sub["entry_price"].values)

        dev_results[name] = {
            "ml_metrics": ml_dict,
            "selected_trades": n_sel,
            "base_friction": p_base.to_dict(),
            "conservative_friction": p_cons.to_dict(),
        }

    with open(exp_dir / "dev_evaluation.json", "w", encoding="utf-8") as f:
        json.dump(dev_results, f, indent=2)

    # Ranking deciles for E4B-4 on Dev
    ranking_summary = {}
    for top_pct in [0.10, 0.20, 0.30, 0.40, 0.50, 1.00]:
        k = max(1, int(len(dev_df) * top_pct))
        top_indices = np.argsort(p_xgb_macro_dev)[::-1][:k]
        sub = dev_df.iloc[top_indices]
        p = compute_performance_metrics(sub["return_at_touch"].values, total_trades_count=len(sub), n_sessions=758, friction=BASE_FRICTION, entry_prices=sub["entry_price"].values)
        ranking_summary[f"top_{int(top_pct*100)}pct"] = {
            "top_pct": top_pct,
            "trades": len(sub),
            "performance": p.to_dict(),
        }
    with open(exp_dir / "ranking_analysis.json", "w", encoding="utf-8") as f:
        json.dump(ranking_summary, f, indent=2)

    # LONG vs SHORT on Dev for E4B-4
    dev_df["p_xgb_macro"] = p_xgb_macro_dev
    dev_selected = dev_df[dev_df["p_xgb_macro"] >= 0.50]
    dev_longs = dev_selected[dev_selected["signal_side"] == 1]
    dev_shorts = dev_selected[dev_selected["signal_side"] == -1]

    p_dev_long = compute_performance_metrics(dev_longs["return_at_touch"].values, total_trades_count=len(dev_longs), n_sessions=758, friction=BASE_FRICTION, entry_prices=dev_longs["entry_price"].values)
    p_dev_short = compute_performance_metrics(dev_shorts["return_at_touch"].values, total_trades_count=len(dev_shorts), n_sessions=758, friction=BASE_FRICTION, entry_prices=dev_shorts["entry_price"].values)

    long_short_summary = {
        "LONG": {"trades": len(dev_longs), "performance": p_dev_long.to_dict()},
        "SHORT": {"trades": len(dev_shorts), "performance": p_dev_short.to_dict()},
    }
    with open(exp_dir / "long_short_analysis.json", "w", encoding="utf-8") as f:
        json.dump(long_short_summary, f, indent=2)

    # 5. Out-of-Sample Evaluation on VALIDATION (2023-2024)
    print("\n[5/6] Performing Single Out-of-Sample Assessment on VALIDATION Partition (2023-2024)...")
    p_lr_val = lr.predict_proba(val_df[tier_a_cols])[:, 1]
    p_rf_val = rf.predict_proba(val_df[tier_a_cols])[:, 1]
    p_xgb_tech_val = xgb_tech.predict_proba(val_df[tier_a_cols])[:, 1]
    p_xgb_macro_val = xgb_macro.predict_proba(val_df[all_cols])[:, 1]

    val_models = [
        ("E4B-0_Donchian_Baseline", np.ones(len(val_df))),
        ("E4B-1_Logistic_Regression", p_lr_val),
        ("E4B-2_Random_Forest", p_rf_val),
        ("E4B-3_XGBoost_Technical", p_xgb_tech_val),
        ("E4B-4_XGBoost_Tech_Macro", p_xgb_macro_val),
    ]

    val_results = {}
    for name, probs in val_models:
        if "Baseline" in name:
            ml_dict = {"log_loss": None, "brier_score": None, "roc_auc": None, "f1": None}
            selected_mask = np.ones(len(val_df), dtype=bool)
        else:
            loss = float(log_loss(val_df["meta_label"], probs))
            brier = float(brier_score_loss(val_df["meta_label"], probs))
            auc = float(roc_auc_score(val_df["meta_label"], probs))
            f1 = float(f1_score(val_df["meta_label"], (probs >= 0.50).astype(int), zero_division=0))
            ml_dict = {"log_loss": round(loss, 4), "brier_score": round(brier, 4), "roc_auc": round(auc, 4), "f1": round(f1, 4)}
            selected_mask = probs >= 0.50

        sel_sub = val_df[selected_mask]
        n_sel = len(sel_sub)
        p_base = compute_performance_metrics(sel_sub["return_at_touch"].values, total_trades_count=n_sel, n_sessions=504, friction=BASE_FRICTION, entry_prices=sel_sub["entry_price"].values)
        p_cons = compute_performance_metrics(sel_sub["return_at_touch"].values, total_trades_count=n_sel, n_sessions=504, friction=CONSERVATIVE_FRICTION, entry_prices=sel_sub["entry_price"].values)

        val_results[name] = {
            "ml_metrics": ml_dict,
            "selected_trades": n_sel,
            "base_friction": p_base.to_dict(),
            "conservative_friction": p_cons.to_dict(),
        }

    with open(exp_dir / "validation_evaluation.json", "w", encoding="utf-8") as f:
        json.dump(val_results, f, indent=2)

    print("\n[6/6] Stage 4B Protocol 2.0 meta-label experiments completed successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
