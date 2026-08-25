"""
scripts/run_stage4a5_selection_audit.py
======================================
Stage 4A.5 Master Strategy Selection Audit Orchestrator:
  - Clean temporal separation: Train (2009-2019) and Development (2020-2022) only for strategy selection.
  - S1 lookback sensitivity analysis (10 to 50 days) on Train+Dev.
  - Frozen Protocol 2.0 S1 evaluation exactly once on Validation (2023-2024).
  - Strict quarantine of Final Holdout (2025-2026 untouched).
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
from src.features.technical import (
    compute_bollinger_bands,
    compute_rsi,
    compute_sma,
)
from src.labeling.triple_barrier import generate_meta_labels


def main() -> int:
    print("=" * 68)
    print("  ES-Quant-Research — Stage 4A.5: Strategy Selection Audit")
    print("=" * 68)

    exp_dir = PROJECT_ROOT / "experiments" / "stage4a5"
    exp_dir.mkdir(parents=True, exist_ok=True)

    canonical_path = PROJECT_ROOT / "data" / "processed" / "es_daily_canonical_full.parquet"
    df_canon = pd.read_parquet(canonical_path)

    # Pre-final period (2009-05-01 to 2024-12-31)
    t_start = pd.Timestamp("2009-05-01", tz="America/New_York")
    t_end = pd.Timestamp("2024-12-31 23:59:59", tz="America/New_York")
    mask = (df_canon["timestamp"] >= t_start) & (df_canon["timestamp"] <= t_end)
    df = df_canon[mask].sort_values("timestamp").reset_index(drop=True)

    max_ts = df["timestamp"].max()
    assert max_ts < pd.Timestamp("2025-01-01", tz="America/New_York"), f"Holdout contamination! Max ts: {max_ts}"
    print(f"\n[1/5] Loaded Pre-Final Dataset: {len(df)} sessions ({df['timestamp'].min().date()} -> {max_ts.date()})")

    train_mask = df["timestamp"] <= pd.Timestamp("2019-12-31 23:59:59", tz="America/New_York")
    dev_mask = (df["timestamp"] >= pd.Timestamp("2020-01-01", tz="America/New_York")) & (df["timestamp"] <= pd.Timestamp("2022-12-31 23:59:59", tz="America/New_York"))
    val_mask = (df["timestamp"] >= pd.Timestamp("2023-01-01", tz="America/New_York")) & (df["timestamp"] <= pd.Timestamp("2024-12-31 23:59:59", tz="America/New_York"))

    # Indicator generation
    print("\n[2/5] Engineering Candidate Signals for S0 to S4...")
    bb20 = compute_bollinger_bands(df["close"], window=20, num_std=2.0)
    sma50 = compute_sma(df["close"], window=50)
    sma200 = compute_sma(df["close"], window=200)
    rsi14 = compute_rsi(df["close"], window=14)

    high20 = df["high"].rolling(20).max().shift(1)
    low20 = df["low"].rolling(20).min().shift(1)
    high50 = df["high"].rolling(50).max().shift(1)
    low50 = df["low"].rolling(50).min().shift(1)

    log_ret = np.log(df["close"] / df["close"].shift(1))
    vol5 = log_ret.rolling(5).std()
    vol20 = log_ret.rolling(20).std()
    vol_ratio = vol5 / vol20

    df["sig_s0"] = 0
    df.loc[df["close"] < bb20["bb_lower"], "sig_s0"] = 1
    df.loc[df["close"] > bb20["bb_upper"], "sig_s0"] = -1

    df["sig_s1"] = 0
    df.loc[df["close"] > high20, "sig_s1"] = 1
    df.loc[df["close"] < low20, "sig_s1"] = -1

    df["sig_s1b"] = 0
    df.loc[df["close"] > high50, "sig_s1b"] = 1
    df.loc[df["close"] < low50, "sig_s1b"] = -1

    df["sig_s2"] = 0
    df.loc[(df["close"] < bb20["bb_lower"]) & (df["close"] > sma200), "sig_s2"] = 1
    df.loc[(df["close"] > bb20["bb_upper"]) & (df["close"] < sma200), "sig_s2"] = -1

    df["sig_s3"] = 0
    df.loc[(df["close"] > high20) & (vol_ratio > 1.0), "sig_s3"] = 1
    df.loc[(df["close"] < low20) & (vol_ratio > 1.0), "sig_s3"] = -1

    df["sig_s4"] = 0
    df.loc[(df["close"] > sma50) & (rsi14 < 40), "sig_s4"] = 1
    df.loc[(df["close"] < sma50) & (rsi14 > 60), "sig_s4"] = -1

    candidates = [
        ("S0_Bollinger", "sig_s0"),
        ("S1_Donchian_20d", "sig_s1"),
        ("S1b_Donchian_50d", "sig_s1b"),
        ("S2_TrendAligned_MR", "sig_s2"),
        ("S3_Vol_Breakout", "sig_s3"),
        ("S4_Hybrid_Pullback", "sig_s4"),
    ]

    # Evaluate Train and Dev separately
    print("\n[3/5] Evaluating Strategy Candidates on Train (2009-2019) and Dev (2020-2022)...")
    train_results, dev_results = {}, {}

    for name, col in candidates:
        # Train
        meta_tr = generate_meta_labels(df[train_mask].reset_index(drop=True), signal_col=col, profit_multiplier=2.0, stop_multiplier=2.0, vertical_horizon=10)
        n_tr = len(meta_tr)
        if n_tr > 0:
            p_tr_base = compute_performance_metrics(meta_tr["return_at_touch"].values, total_trades_count=n_tr, n_sessions=2698, friction=BASE_FRICTION, entry_prices=meta_tr["entry_price"].values)
            p_tr_cons = compute_performance_metrics(meta_tr["return_at_touch"].values, total_trades_count=n_tr, n_sessions=2698, friction=CONSERVATIVE_FRICTION, entry_prices=meta_tr["entry_price"].values)
            train_results[name] = {
                "trades": n_tr,
                "longs": int((meta_tr["signal_side"] == 1).sum()),
                "shorts": int((meta_tr["signal_side"] == -1).sum()),
                "base_friction": p_tr_base.to_dict(),
                "conservative_friction": p_tr_cons.to_dict(),
            }

        # Dev
        meta_dev = generate_meta_labels(df[dev_mask].reset_index(drop=True), signal_col=col, profit_multiplier=2.0, stop_multiplier=2.0, vertical_horizon=10)
        n_dev = len(meta_dev)
        if n_dev > 0:
            p_dev_base = compute_performance_metrics(meta_dev["return_at_touch"].values, total_trades_count=n_dev, n_sessions=758, friction=BASE_FRICTION, entry_prices=meta_dev["entry_price"].values)
            p_dev_cons = compute_performance_metrics(meta_dev["return_at_touch"].values, total_trades_count=n_dev, n_sessions=758, friction=CONSERVATIVE_FRICTION, entry_prices=meta_dev["entry_price"].values)
            dev_results[name] = {
                "trades": n_dev,
                "longs": int((meta_dev["signal_side"] == 1).sum()),
                "shorts": int((meta_dev["signal_side"] == -1).sum()),
                "base_friction": p_dev_base.to_dict(),
                "conservative_friction": p_dev_cons.to_dict(),
            }

    with open(exp_dir / "train_comparison.json", "w", encoding="utf-8") as f:
        json.dump(train_results, f, indent=2)
    with open(exp_dir / "dev_comparison.json", "w", encoding="utf-8") as f:
        json.dump(dev_results, f, indent=2)

    # Donchian Lookback Robustness on Train+Dev
    print("\n[4/5] Running Donchian Lookback Robustness Sensitivity (10 to 50 days)...")
    tr_dev_mask = train_mask | dev_mask
    df_tr_dev = df[tr_dev_mask].reset_index(drop=True)
    lookback_results = {}

    for L in [10, 15, 20, 30, 40, 50]:
        hi = df_tr_dev["high"].rolling(L).max().shift(1)
        lo = df_tr_dev["low"].rolling(L).min().shift(1)
        sig = pd.Series(0, index=df_tr_dev.index)
        sig[df_tr_dev["close"] > hi] = 1
        sig[df_tr_dev["close"] < lo] = -1

        df_temp = df_tr_dev.copy()
        df_temp["sig"] = sig
        meta_l = generate_meta_labels(df_temp, signal_col="sig", profit_multiplier=2.0, stop_multiplier=2.0, vertical_horizon=10)
        n_l = len(meta_l)
        p_l = compute_performance_metrics(meta_l["return_at_touch"].values, total_trades_count=n_l, n_sessions=len(df_tr_dev), friction=BASE_FRICTION, entry_prices=meta_l["entry_price"].values)
        lookback_results[f"lookback_{L}d"] = {
            "lookback": L,
            "trades": n_l,
            "longs": int((meta_l["signal_side"] == 1).sum()),
            "shorts": int((meta_l["signal_side"] == -1).sum()),
            "performance": p_l.to_dict(),
        }

    with open(exp_dir / "donchian_lookback_sensitivity.json", "w", encoding="utf-8") as f:
        json.dump(lookback_results, f, indent=2)

    # Single Out-of-Sample Evaluation on Validation
    print("\n[5/5] Performing Single Frozen Out-of-Sample Evaluation on Validation (2023-2024)...")
    df_val = df[val_mask].reset_index(drop=True)
    hi20_val = df_val["high"].rolling(20).max().shift(1)
    lo20_val = df_val["low"].rolling(20).min().shift(1)

    df_val["sig_s1"] = 0
    df_val.loc[df_val["close"] > hi20_val, "sig_s1"] = 1
    df_val.loc[df_val["close"] < lo20_val, "sig_s1"] = -1

    meta_val = generate_meta_labels(df_val, signal_col="sig_s1", profit_multiplier=2.0, stop_multiplier=2.0, vertical_horizon=10)
    p_val_base = compute_performance_metrics(meta_val["return_at_touch"].values, total_trades_count=len(meta_val), n_sessions=len(df_val), friction=BASE_FRICTION, entry_prices=meta_val["entry_price"].values)
    p_val_cons = compute_performance_metrics(meta_val["return_at_touch"].values, total_trades_count=len(meta_val), n_sessions=len(df_val), friction=CONSERVATIVE_FRICTION, entry_prices=meta_val["entry_price"].values)

    longs_val = meta_val[meta_val["signal_side"] == 1]
    shorts_val = meta_val[meta_val["signal_side"] == -1]

    p_val_long = compute_performance_metrics(longs_val["return_at_touch"].values, total_trades_count=len(longs_val), n_sessions=len(df_val), friction=BASE_FRICTION, entry_prices=longs_val["entry_price"].values)
    p_val_short = compute_performance_metrics(shorts_val["return_at_touch"].values, total_trades_count=len(shorts_val), n_sessions=len(df_val), friction=BASE_FRICTION, entry_prices=shorts_val["entry_price"].values)

    val_summary = {
        "evaluation_period": "2023-01-01 to 2024-12-31",
        "validation_sessions": len(df_val),
        "total_trades": len(meta_val),
        "long_trades": len(longs_val),
        "short_trades": len(shorts_val),
        "base_friction": p_val_base.to_dict(),
        "conservative_friction": p_val_cons.to_dict(),
        "long_performance": p_val_long.to_dict(),
        "short_performance": p_val_short.to_dict(),
    }
    with open(exp_dir / "validation_frozen_s1.json", "w", encoding="utf-8") as f:
        json.dump(val_summary, f, indent=2)

    print("\nStage 4A.5 strategy selection audit completed successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
