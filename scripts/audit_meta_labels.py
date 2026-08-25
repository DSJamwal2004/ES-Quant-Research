"""
scripts/audit_meta_labels.py
============================
Meta-Labeling & Triple-Barrier Target Empirical Audit and Sensitivity Study.

Performs:
  1. Primary strategy signal frequency breakdown (LONG, SHORT, FLAT).
  2. Side-conditioned meta-label distribution calculation.
  3. Descriptive barrier sensitivity study across PT/SL combinations.
  4. Same-bar ambiguity and vertical expiration policy evaluation.
"""

from __future__ import annotations

from pathlib import Path
import sys
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.labeling.triple_barrier import generate_meta_labels


def run_meta_label_audit() -> None:
    features_full_path = PROJECT_ROOT / "data" / "processed" / "es_features_full.parquet"
    if not features_full_path.exists():
        print(f"[ERROR] Features file not found at {features_full_path}")
        return

    df_feat = pd.read_parquet(features_full_path)
    n_sessions = len(df_feat)
    print("=" * 68)
    print("  ES-Quant-Research — Stage 2D: Meta-Labeling Empirical Audit")
    print("=" * 68)

    # ------------------------------------------------------------
    # 1. Primary Signal Breakdown
    # ------------------------------------------------------------
    print("\n--- 1. Primary Strategy Signal Breakdown (Bollinger Bands 20, 2.0 std) ---")
    sig_counts = df_feat["bb_signal"].value_counts()
    long_count = int(sig_counts.get(1, 0))
    short_count = int(sig_counts.get(-1, 0))
    flat_count = int(sig_counts.get(0, 0))
    total_trades = long_count + short_count

    print(f"Total Sessions       : {n_sessions:,}")
    print(f"LONG Signals  (+1)   : {long_count:,} ({long_count/n_sessions*100:.2f}%)")
    print(f"SHORT Signals (-1)   : {short_count:,} ({short_count/n_sessions*100:.2f}%)")
    print(f"FLAT Sessions ( 0)   : {flat_count:,} ({flat_count/n_sessions*100:.2f}%)")
    print(f"Active Trade Sessions: {total_trades:,} ({total_trades/n_sessions*100:.2f}%)")

    # Average distance beyond bands
    lower_overshoot = (df_feat["bb_lower"] - df_feat["close"])[df_feat["bb_signal"] == 1]
    upper_overshoot = (df_feat["close"] - df_feat["bb_upper"])[df_feat["bb_signal"] == -1]
    print(f"Avg Long Distance Beyond Lower Band : {lower_overshoot.mean():.2f} pts")
    print(f"Avg Short Distance Beyond Upper Band: {upper_overshoot.mean():.2f} pts")

    # ────────────────────────────────────────────────────────────
    # 2. Side-Conditioned Meta-Label Distribution (Base: PT=1.5, SL=1.0)
    # ────────────────────────────────────────────────────────────
    print("\n--- 2. Side-Conditioned Meta-Labels on Primary Trades (PT=1.5, SL=1.0, h=10) ---")
    df_meta_base = generate_meta_labels(
        df_feat,
        signal_col="bb_signal",
        profit_multiplier=1.5,
        stop_multiplier=1.0,
        vertical_horizon=10,
        vertical_barrier_policy="failure",
        same_bar_policy="stop_first",
    )

    n_events = len(df_meta_base)
    success_count = int((df_meta_base["meta_label"] == 1).sum())
    fail_count = int((df_meta_base["meta_label"] == 0).sum())
    hit_dist = df_meta_base["barrier_hit"].value_counts().to_dict()

    print(f"Candidate Trade Events Evaluated: {n_events:,}")
    print(f"Meta-Label 1 (Successful Trade) : {success_count:,} ({success_count/n_events*100:.2f}%)")
    print(f"Meta-Label 0 (Failed / Timeout) : {fail_count:,} ({fail_count/n_events*100:.2f}%)")
    print(f"Barrier Hits Breakdown          : {hit_dist}")
    print(f"Average Holding Horizon         : {df_meta_base['horizon_bars'].mean():.2f} sessions")
    print(f"Median Holding Horizon          : {df_meta_base['horizon_bars'].median():.1f} sessions")

    # Breakdown by side
    long_events = df_meta_base[df_meta_base["signal_side"] == 1]
    short_events = df_meta_base[df_meta_base["signal_side"] == -1]
    long_success = (long_events["meta_label"] == 1).sum()
    short_success = (short_events["meta_label"] == 1).sum()

    print(f"\nLONG Trade Success Rate : {long_success}/{len(long_events)} ({long_success/len(long_events)*100:.2f}%)")
    print(f"SHORT Trade Success Rate: {short_success}/{len(short_events)} ({short_success/len(short_events)*100:.2f}%)")

    # ────────────────────────────────────────────────────────────
    # 3. Descriptive Barrier Sensitivity Study (Fixed Training/Dev Split)
    # ────────────────────────────────────────────────────────────
    print("\n--- 3. Descriptive Barrier Sensitivity Study (Historical Dev Window: 2009-2022) ---")
    dev_mask = df_feat["timestamp"] < pd.Timestamp("2023-01-01", tz="America/New_York")
    df_dev = df_feat[dev_mask].copy().reset_index(drop=True)

    combos = [
        (1.5, 1.0),
        (1.5, 1.5),
        (2.0, 1.0),
        (2.0, 1.5),
        (2.0, 2.0),
    ]

    print(f"{'PT / SL':<10} | {'Events':<8} | {'Meta=1 (%)':<12} | {'Meta=0 (%)':<12} | {'Avg Hold':<10} | {'Profit Hit':<10} | {'Stop Hit':<10} | {'Vertical':<10} | {'Ambiguous':<10}")
    print("-" * 105)

    for pt, sl in combos:
        df_res = generate_meta_labels(
            df_dev,
            signal_col="bb_signal",
            profit_multiplier=pt,
            stop_multiplier=sl,
            vertical_horizon=10,
            vertical_barrier_policy="failure",
            same_bar_policy="stop_first",
        )
        n_ev = len(df_res)
        m1 = (df_res["meta_label"] == 1).sum()
        m0 = (df_res["meta_label"] == 0).sum()
        avg_h = df_res["horizon_bars"].mean()
        hits = df_res["barrier_hit"].value_counts().to_dict()
        n_profit = hits.get("profit", 0)
        n_stop = hits.get("stop", 0)
        n_vert = hits.get("vertical", 0)
        n_amb = hits.get("ambiguous_stop", 0)

        print(
            f"{pt:.1f} / {sl:.1f}   | {n_ev:<8} | {m1/n_ev*100:6.2f}% ({m1}) | {m0/n_ev*100:6.2f}% ({m0}) | "
            f"{avg_h:5.2f} bars | {n_profit:<10} | {n_stop:<10} | {n_vert:<10} | {n_amb:<10}"
        )

    # ────────────────────────────────────────────────────────────
    # 4. Vertical Expiration Policy Sensitivity
    # ────────────────────────────────────────────────────────────
    print("\n--- 4. Vertical Expiration Policy Comparison (Base PT=1.5, SL=1.0) ---")
    for pol in ["failure", "return_sign", "exclude"]:
        df_pol = generate_meta_labels(
            df_feat,
            signal_col="bb_signal",
            profit_multiplier=1.5,
            stop_multiplier=1.0,
            vertical_horizon=10,
            vertical_barrier_policy=pol,
            same_bar_policy="stop_first",
        )
        m1_pol = (df_pol["meta_label"] == 1).sum()
        tot_pol = len(df_pol)
        print(f"Policy '{pol:<12}': Events={tot_pol}, Meta=1: {m1_pol} ({m1_pol/tot_pol*100:.2f}%), Meta=0: {tot_pol - m1_pol} ({(tot_pol - m1_pol)/tot_pol*100:.2f}%)")

    # ────────────────────────────────────────────────────────────
    # 5. Same-Bar Ambiguity Policy Comparison
    # ────────────────────────────────────────────────────────────
    print("\n--- 5. Same-Bar Ambiguity Policy Comparison ---")
    for sb_pol in ["stop_first", "exclude"]:
        df_sb = generate_meta_labels(
            df_feat,
            signal_col="bb_signal",
            profit_multiplier=1.5,
            stop_multiplier=1.0,
            vertical_horizon=10,
            vertical_barrier_policy="failure",
            same_bar_policy=sb_pol,
        )
        m1_sb = (df_sb["meta_label"] == 1).sum()
        tot_sb = len(df_sb)
        print(f"Same-Bar '{sb_pol:<10}': Events={tot_sb}, Meta=1: {m1_sb} ({m1_sb/tot_sb*100:.2f}%), Meta=0: {tot_sb - m1_sb} ({(tot_sb - m1_sb)/tot_sb*100:.2f}%)")


if __name__ == "__main__":
    run_meta_label_audit()
