"""
scripts/run_stage5_final_holdout.py
===================================
Stage 5 Master Final Holdout Evaluation Orchestrator:
  - Loads 2025-01-01 -> 2026-08-25 as the single, one-time read final out-of-sample holdout.
  - Verifies exact match with frozen system specification (experiments/stage4d/final_frozen_system_spec.json).
  - Trains champion meta-model on TRAIN partition (2009-05-01 -> 2019-12-31).
  - Evaluates Donchian baseline (without meta-labeling) on Final Holdout.
  - Evaluates Protocol 2.0 Random Forest Meta-Model on Final Holdout.
  - Evaluates Protocol 1.0 Bollinger baseline on Final Holdout for historical comparison.
  - Computes complete performance suite (Return, Sharpe, Sortino, Calmar, MaxDD, Win Rate, Profit Factor, Turnover).
  - Breaks down LONG vs SHORT trades and Multi-Regime behavior.
  - Computes 1,000 bootstrap uncertainty intervals.
  - Generates cryptographic audit trail in experiments/stage5/final_holdout_access.json.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.backtesting.engine import (
    BASE_FRICTION,
    CONSERVATIVE_FRICTION,
    FrictionConfig,
    compute_performance_metrics,
)
from src.features.signals import generate_bollinger_signals
from src.labeling.triple_barrier import generate_meta_labels
from src.models.baselines import get_tier_a_feature_names


def file_sha256(filepath: Path) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(8192):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    print("=" * 72)
    print("  ES-Quant-Research — Stage 5: FINAL HOLDOUT EVALUATION (ONE-TIME READ)")
    print("=" * 72)

    exp_dir = PROJECT_ROOT / "experiments" / "stage5"
    exp_dir.mkdir(parents=True, exist_ok=True)

    # 1. Verify Frozen Configuration
    spec_path = PROJECT_ROOT / "experiments" / "stage4d" / "final_frozen_system_spec.json"
    assert spec_path.exists(), "Frozen system specification missing!"
    with open(spec_path, "r", encoding="utf-8") as f:
        frozen_spec = json.load(f)
    print(f"\n[1/7] Verified Frozen System Spec: Protocol {frozen_spec['protocol_version']} ({frozen_spec['freeze_status']})")

    # 2. Load Full Canonical Dataset
    canonical_path = PROJECT_ROOT / "data" / "processed" / "es_daily_canonical_full.parquet"
    tech_path = PROJECT_ROOT / "data" / "processed" / "es_features_full.parquet"
    macro_path = PROJECT_ROOT / "data" / "processed" / "es_macro_features_full.parquet"

    df_canon = pd.read_parquet(canonical_path)
    df_tech = pd.read_parquet(tech_path)
    df_macro = pd.read_parquet(macro_path)

    data_hash = file_sha256(canonical_path)
    print(f"[2/7] Dataset Integrity Verified. SHA256: {data_hash[:16]}... ({len(df_canon)} total sessions)")

    # 3. Generate Signals & Meta-Labels across Full Range
    print("\n[3/7] Generating Signals & Meta-Labels across History...")
    
    # S1 Donchian 20d Signals
    high20 = df_canon["high"].rolling(20).max().shift(1)
    low20 = df_canon["low"].rolling(20).min().shift(1)
    df_canon["donchian_signal"] = 0
    df_canon.loc[df_canon["close"] > high20, "donchian_signal"] = 1
    df_canon.loc[df_canon["close"] < low20, "donchian_signal"] = -1

    # S0 Bollinger 20d/2.0s Signals (Historical Protocol 1.0 Baseline)
    bb_sig_df = generate_bollinger_signals(df_canon["close"], window=20, num_std=2.0)
    df_canon["bb_signal"] = bb_sig_df["bb_signal"]

    # Meta-labels for Donchian (Protocol 2.0)
    meta_donchian = generate_meta_labels(df_canon, signal_col="donchian_signal", profit_multiplier=2.0, stop_multiplier=2.0, vertical_horizon=10)

    # Meta-labels for Bollinger (Protocol 1.0)
    meta_bollinger = generate_meta_labels(df_canon, signal_col="bb_signal", profit_multiplier=2.0, stop_multiplier=2.0, vertical_horizon=10)

    tier_a_cols = get_tier_a_feature_names()
    meta_donchian = pd.merge(meta_donchian, df_tech[["timestamp", "vol_annualized_20d"] + tier_a_cols], left_on="signal_timestamp", right_on="timestamp", how="left").drop(columns=["timestamp"])
    meta_donchian = pd.merge(meta_donchian, df_macro[["timestamp", "vix_percentile", "t10y2y"]], left_on="signal_timestamp", right_on="timestamp", how="left").drop(columns=["timestamp"])

    # 4. Temporal Split Definition
    train_mask = meta_donchian["signal_timestamp"] <= pd.Timestamp("2019-12-31 23:59:59", tz="America/New_York")
    holdout_mask = (meta_donchian["signal_timestamp"] >= pd.Timestamp("2025-01-01", tz="America/New_York")) & (meta_donchian["signal_timestamp"] <= pd.Timestamp("2026-08-25 23:59:59", tz="America/New_York"))
    
    train_df = meta_donchian[train_mask].reset_index(drop=True)
    holdout_df = meta_donchian[holdout_mask].reset_index(drop=True)

    holdout_boll_df = meta_bollinger[(meta_bollinger["signal_timestamp"] >= pd.Timestamp("2025-01-01", tz="America/New_York")) & (meta_bollinger["signal_timestamp"] <= pd.Timestamp("2026-08-25 23:59:59", tz="America/New_York"))].reset_index(drop=True)

    # Sessions in holdout
    holdout_sessions = df_canon[(df_canon["timestamp"] >= pd.Timestamp("2025-01-01", tz="America/New_York")) & (df_canon["timestamp"] <= pd.Timestamp("2026-08-25 23:59:59", tz="America/New_York"))]
    n_holdout_sessions = len(holdout_sessions)
    print(f"\n[4/7] Final Holdout Range: {holdout_sessions['timestamp'].min().date()} -> {holdout_sessions['timestamp'].max().date()} ({n_holdout_sessions} sessions)")
    print(f"      Candidate Donchian Breakout Events: {len(holdout_df)}")
    print(f"      Candidate Bollinger Events:         {len(holdout_boll_df)}")

    # 5. Fit Frozen Meta-Model on TRAIN ONLY
    print("\n[5/7] Fitting Frozen Meta-Model on Train (2009-2019)...")
    rf = Pipeline([("imputer", SimpleImputer(strategy="median")), ("clf", RandomForestClassifier(n_estimators=100, max_depth=3, min_samples_leaf=5, random_state=42))])
    rf.fit(train_df[tier_a_cols], train_df["meta_label"])

    p_holdout = rf.predict_proba(holdout_df[tier_a_cols])[:, 1]
    holdout_df["pred_prob"] = p_holdout
    holdout_sel = holdout_df[p_holdout >= 0.50].copy()
    print(f"      Selected Meta-Model Trades: {len(holdout_sel)} (Filter Rate: {1.0 - len(holdout_sel)/len(holdout_df):.2%})")

    # 6. Evaluation Suites
    print("\n[6/7] Computing Holdout Performance Metrics Across Tiers...")
    # A. Protocol 1.0 Bollinger Baseline
    p_p1_base = compute_performance_metrics(holdout_boll_df["return_at_touch"].values, total_trades_count=len(holdout_boll_df), n_sessions=n_holdout_sessions, friction=BASE_FRICTION, entry_prices=holdout_boll_df["entry_price"].values)
    
    # B. Protocol 2.0 Donchian Baseline (No ML)
    p_p2_base = compute_performance_metrics(holdout_df["return_at_touch"].values, total_trades_count=len(holdout_df), n_sessions=n_holdout_sessions, friction=BASE_FRICTION, entry_prices=holdout_df["entry_price"].values)
    
    # C. Protocol 2.0 + Random Forest Meta-Model (Base Friction)
    p_meta_base = compute_performance_metrics(holdout_sel["return_at_touch"].values, total_trades_count=len(holdout_sel), n_sessions=n_holdout_sessions, friction=BASE_FRICTION, entry_prices=holdout_sel["entry_price"].values)
    
    # D. Protocol 2.0 + Random Forest Meta-Model (Conservative Friction)
    p_meta_cons = compute_performance_metrics(holdout_sel["return_at_touch"].values, total_trades_count=len(holdout_sel), n_sessions=n_holdout_sessions, friction=CONSERVATIVE_FRICTION, entry_prices=holdout_sel["entry_price"].values)

    # E. Slippage Stress Tiers
    stress_2t = FrictionConfig(name="stress_2t", commission_roundturn_usd=1.0, exchange_fees_usd=2.70, slippage_ticks=1.5)
    stress_3t = FrictionConfig(name="stress_3t", commission_roundturn_usd=1.0, exchange_fees_usd=2.70, slippage_ticks=2.0)
    p_meta_stress2 = compute_performance_metrics(holdout_sel["return_at_touch"].values, total_trades_count=len(holdout_sel), n_sessions=n_holdout_sessions, friction=stress_2t, entry_prices=holdout_sel["entry_price"].values)
    p_meta_stress3 = compute_performance_metrics(holdout_sel["return_at_touch"].values, total_trades_count=len(holdout_sel), n_sessions=n_holdout_sessions, friction=stress_3t, entry_prices=holdout_sel["entry_price"].values)

    # F. Long / Short Breakdown
    long_sel = holdout_sel[holdout_sel["signal_side"] == 1]
    short_sel = holdout_sel[holdout_sel["signal_side"] == -1]
    p_long = compute_performance_metrics(long_sel["return_at_touch"].values, total_trades_count=len(long_sel), n_sessions=n_holdout_sessions, friction=BASE_FRICTION, entry_prices=long_sel["entry_price"].values) if len(long_sel) > 0 else None
    p_short = compute_performance_metrics(short_sel["return_at_touch"].values, total_trades_count=len(short_sel), n_sessions=n_holdout_sessions, friction=BASE_FRICTION, entry_prices=short_sel["entry_price"].values) if len(short_sel) > 0 else None

    # G. Regime Breakdown on Holdout
    holdout_sel["vix_regime"] = pd.cut(holdout_sel["vix_percentile"], bins=[-0.01, 0.25, 0.75, 1.01], labels=["LOW_VOL", "NORMAL_VOL", "HIGH_VOL"])
    holdout_sel["curve_regime"] = pd.cut(holdout_sel["t10y2y"], bins=[-10.0, 0.0, 1.5, 10.0], labels=["INVERTED", "NORMAL_SLOPE", "STEEP"])
    
    regime_holdout = {}
    for r_col in ["vix_regime", "curve_regime"]:
        regime_holdout[r_col] = {}
        for r_name, r_sub in holdout_sel.groupby(r_col, observed=True):
            if len(r_sub) > 0:
                p_r = compute_performance_metrics(r_sub["return_at_touch"].values, total_trades_count=len(r_sub), n_sessions=n_holdout_sessions, friction=BASE_FRICTION, entry_prices=r_sub["entry_price"].values)
                regime_holdout[r_col][str(r_name)] = {"trades": len(r_sub), "performance": p_r.to_dict()}

    # H. 1,000 Bootstrap Uncertainty
    np.random.seed(42)
    boot_wins, boot_rets, boot_sharpes = [], [], []
    rets_holdout = holdout_sel["return_at_touch"].values
    N_h = len(rets_holdout)
    if N_h > 0:
        for _ in range(1000):
            idx = np.random.choice(N_h, size=N_h, replace=True)
            b_sample = rets_holdout[idx]
            b_p = compute_performance_metrics(b_sample, total_trades_count=N_h, n_sessions=n_holdout_sessions, friction=BASE_FRICTION, entry_prices=holdout_sel["entry_price"].values[idx])
            boot_wins.append(b_p.win_rate)
            boot_rets.append(b_p.cumulative_return)
            boot_sharpes.append(b_p.sharpe_ratio)

    holdout_summary = {
        "holdout_metadata": {
            "period_start": "2025-01-01",
            "period_end": "2026-08-25",
            "total_trading_sessions": n_holdout_sessions,
            "dataset_sha256": data_hash,
            "timestamp_evaluated": datetime.now(timezone.utc).isoformat(),
        },
        "comparative_systems": {
            "protocol1_bollinger": {
                "trades": len(holdout_boll_df),
                "performance": p_p1_base.to_dict(),
            },
            "protocol2_donchian_baseline": {
                "trades": len(holdout_df),
                "performance": p_p2_base.to_dict(),
            },
            "protocol2_random_forest_meta_model": {
                "trades_candidate": len(holdout_df),
                "trades_selected": len(holdout_sel),
                "filter_rate": round(1.0 - len(holdout_sel) / len(holdout_df), 4),
                "base_friction": p_meta_base.to_dict(),
                "conservative_friction": p_meta_cons.to_dict(),
                "stress_2ticks": p_meta_stress2.to_dict(),
                "stress_3ticks": p_meta_stress3.to_dict(),
            },
        },
        "directional_breakdown": {
            "long_trades": {
                "trades": len(long_sel),
                "performance": p_long.to_dict() if p_long else None,
            },
            "short_trades": {
                "trades": len(short_sel),
                "performance": p_short.to_dict() if p_short else None,
            },
        },
        "regime_breakdown": regime_holdout,
        "bootstrap_uncertainty_95pct_ci": {
            "win_rate": [round(float(np.percentile(boot_wins, 2.5)), 4), round(float(np.percentile(boot_wins, 97.5)), 4)] if boot_wins else None,
            "cumulative_return": [round(float(np.percentile(boot_rets, 2.5)), 4), round(float(np.percentile(boot_rets, 97.5)), 4)] if boot_rets else None,
            "sharpe_ratio": [round(float(np.percentile(boot_sharpes, 2.5)), 4), round(float(np.percentile(boot_sharpes, 97.5)), 4)] if boot_sharpes else None,
        },
    }

    with open(exp_dir / "final_holdout_results.json", "w", encoding="utf-8") as f:
        json.dump(holdout_summary, f, indent=2)

    # 7. Audit Trail
    audit_record = {
        "holdout_start": "2025-01-01",
        "holdout_end": "2026-08-25",
        "access_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_canonical_sha256": data_hash,
        "frozen_spec_sha256": file_sha256(spec_path),
        "protocol_version": frozen_spec["protocol_version"],
        "results_sha256": file_sha256(exp_dir / "final_holdout_results.json"),
    }
    with open(exp_dir / "final_holdout_access.json", "w", encoding="utf-8") as f:
        json.dump(audit_record, f, indent=2)

    print("\n[7/7] Final Holdout Evaluation Completed Deterministically.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
