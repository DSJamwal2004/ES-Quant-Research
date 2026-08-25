"""
scripts/run_stage4a_research.py
===============================
Stage 4A Protocol 2.0 Primary Strategy Research Orchestrator:
  - Evaluates primary strategy candidates S0 to S4 on pre-final ES futures data (2009-2024).
  - S0: Bollinger Mean Reversion (Reference Baseline)
  - S1: Donchian Trend Breakout (20-day lookback)
  - S1b: Donchian Trend Breakout (50-day lookback)
  - S2: Trend-Aligned Mean Reversion (Bollinger + 200-day SMA)
  - S3: Volatility Breakout (Donchian + Realized Vol Ratio)
  - S4: Hybrid Regime-Aware Strategy (Trend Pullback)
  - Evaluates signal statistics, economic metrics (base & conservative friction), regimes, and LONG/SHORT asymmetry.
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
    print("  ES-Quant-Research — Stage 4A: Protocol 2.0 Strategy Research")
    print("=" * 68)

    exp_dir = PROJECT_ROOT / "experiments" / "stage4a"
    exp_dir.mkdir(parents=True, exist_ok=True)

    canonical_path = PROJECT_ROOT / "data" / "processed" / "es_daily_canonical_full.parquet"
    df_canon = pd.read_parquet(canonical_path)

    # Strictly quarantine final holdout (2009-05-01 to 2024-12-31)
    t_start = pd.Timestamp("2009-05-01", tz="America/New_York")
    t_end = pd.Timestamp("2024-12-31 23:59:59", tz="America/New_York")
    mask = (df_canon["timestamp"] >= t_start) & (df_canon["timestamp"] <= t_end)
    df = df_canon[mask].sort_values("timestamp").reset_index(drop=True)

    max_ts = df["timestamp"].max()
    assert max_ts < pd.Timestamp("2025-01-01", tz="America/New_York"), f"Holdout contamination! Max ts: {max_ts}"
    print(f"\n[1/5] Loaded Pre-Final Dataset: {len(df)} sessions ({df['timestamp'].min().date()} -> {max_ts.date()})")

    # Technical indicator calculations
    print("\n[2/5] Computing Technical Indicators & Candidate Strategy Signals...")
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

    # 1. S0: Bollinger Mean Reversion (Reference Baseline)
    df["sig_s0"] = 0
    df.loc[df["close"] < bb20["bb_lower"], "sig_s0"] = 1
    df.loc[df["close"] > bb20["bb_upper"], "sig_s0"] = -1

    # 2. S1: Donchian Trend Breakout (20-day)
    df["sig_s1"] = 0
    df.loc[df["close"] > high20, "sig_s1"] = 1
    df.loc[df["close"] < low20, "sig_s1"] = -1

    # 2b. S1b: Donchian Trend Breakout (50-day)
    df["sig_s1b"] = 0
    df.loc[df["close"] > high50, "sig_s1b"] = 1
    df.loc[df["close"] < low50, "sig_s1b"] = -1

    # 3. S2: Trend-Aligned Mean Reversion (Bollinger 20 + SMA 200)
    df["sig_s2"] = 0
    df.loc[(df["close"] < bb20["bb_lower"]) & (df["close"] > sma200), "sig_s2"] = 1
    df.loc[(df["close"] > bb20["bb_upper"]) & (df["close"] < sma200), "sig_s2"] = -1

    # 4. S3: Volatility Breakout (Donchian 20 + Vol Ratio > 1.0)
    df["sig_s3"] = 0
    df.loc[(df["close"] > high20) & (vol_ratio > 1.0), "sig_s3"] = 1
    df.loc[(df["close"] < low20) & (vol_ratio > 1.0), "sig_s3"] = -1

    # 5. S4: Hybrid Regime-Aware Strategy (Trend Pullback: SMA50 + RSI14 < 40)
    df["sig_s4"] = 0
    df.loc[(df["close"] > sma50) & (rsi14 < 40), "sig_s4"] = 1
    df.loc[(df["close"] < sma50) & (rsi14 > 60), "sig_s4"] = -1

    candidates = [
        ("S0_Bollinger_Baseline", "sig_s0"),
        ("S1_Trend_Breakout_20", "sig_s1"),
        ("S1b_Trend_Breakout_50", "sig_s1b"),
        ("S2_TrendAligned_MR_SMA200", "sig_s2"),
        ("S3_Vol_Breakout", "sig_s3"),
        ("S4_Hybrid_TrendPullback", "sig_s4"),
    ]

    # Evaluate candidates
    print("\n[3/5] Evaluating Candidate Primary Strategies under Frozen TBM Engine...")
    candidate_summary = {}
    s1_meta_labels = None

    for name, col in candidates:
        meta_df = generate_meta_labels(df, signal_col=col, profit_multiplier=2.0, stop_multiplier=2.0, vertical_horizon=10)
        n_trades = len(meta_df)
        if n_trades > 0:
            n_long = int((meta_df["signal_side"] == 1).sum())
            n_short = int((meta_df["signal_side"] == -1).sum())
            p_base = compute_performance_metrics(meta_df["return_at_touch"].values, total_trades_count=n_trades, n_sessions=len(df), friction=BASE_FRICTION, entry_prices=meta_df["entry_price"].values)
            p_cons = compute_performance_metrics(meta_df["return_at_touch"].values, total_trades_count=n_trades, n_sessions=len(df), friction=CONSERVATIVE_FRICTION, entry_prices=meta_df["entry_price"].values)
            
            candidate_summary[name] = {
                "signal_column": col,
                "total_trades": n_trades,
                "long_trades": n_long,
                "short_trades": n_short,
                "base_friction": p_base.to_dict(),
                "conservative_friction": p_cons.to_dict(),
            }
            if name == "S1_Trend_Breakout_20":
                s1_meta_labels = meta_df.copy()

    with open(exp_dir / "candidate_strategy_comparison.json", "w", encoding="utf-8") as f:
        json.dump(candidate_summary, f, indent=2)

    # Detailed Regime & Asymmetry Analysis on S1 Champion
    print("\n[4/5] Conducting Detailed Regime & Robustness Analysis on S1 Champion...")
    df_macro = pd.read_parquet(PROJECT_ROOT / "data" / "processed" / "es_macro_features_full.parquet")
    s1_meta = pd.merge(s1_meta_labels, df_macro, left_on="signal_timestamp", right_on="timestamp", how="left")
    s1_meta["vix_regime"] = pd.cut(s1_meta["vix_percentile"], bins=[-0.01, 0.25, 0.75, 1.01], labels=["LOW_VOL", "NORMAL_VOL", "HIGH_VOL"])
    s1_meta["curve_regime"] = pd.cut(s1_meta["t10y2y"], bins=[-10.0, 0.0, 1.5, 10.0], labels=["INVERTED", "NORMAL_SLOPE", "STEEP"])
    s1_meta["year"] = s1_meta["signal_timestamp"].dt.year

    regime_breakdown = {}
    for group_col in ["vix_regime", "curve_regime"]:
        regime_breakdown[group_col] = {}
        for reg, grp in s1_meta.groupby(group_col, observed=True):
            p = compute_performance_metrics(grp["return_at_touch"].values, total_trades_count=len(grp), n_sessions=len(df), friction=BASE_FRICTION, entry_prices=grp["entry_price"].values)
            regime_breakdown[group_col][str(reg)] = {
                "trades": len(grp),
                "longs": int((grp["signal_side"] == 1).sum()),
                "shorts": int((grp["signal_side"] == -1).sum()),
                "performance": p.to_dict(),
            }

    with open(exp_dir / "s1_breakout_regime_analysis.json", "w", encoding="utf-8") as f:
        json.dump(regime_breakdown, f, indent=2)

    # LONG vs SHORT
    longs_s1 = s1_meta[s1_meta["signal_side"] == 1]
    shorts_s1 = s1_meta[s1_meta["signal_side"] == -1]
    p_long_s1 = compute_performance_metrics(longs_s1["return_at_touch"].values, total_trades_count=len(longs_s1), n_sessions=len(df), friction=BASE_FRICTION, entry_prices=longs_s1["entry_price"].values)
    p_short_s1 = compute_performance_metrics(shorts_s1["return_at_touch"].values, total_trades_count=len(shorts_s1), n_sessions=len(df), friction=BASE_FRICTION, entry_prices=shorts_s1["entry_price"].values)

    asymmetry_s1 = {
        "LONG": {"trades": len(longs_s1), "performance": p_long_s1.to_dict()},
        "SHORT": {"trades": len(shorts_s1), "performance": p_short_s1.to_dict()},
    }
    with open(exp_dir / "s1_breakout_long_short.json", "w", encoding="utf-8") as f:
        json.dump(asymmetry_s1, f, indent=2)

    # Year-by-Year S1
    annual_s1 = {}
    for yr, grp in s1_meta.groupby("year"):
        p_yr = compute_performance_metrics(grp["return_at_touch"].values, total_trades_count=len(grp), n_sessions=252, friction=BASE_FRICTION, entry_prices=grp["entry_price"].values)
        annual_s1[str(yr)] = {
            "year": int(yr),
            "trades": len(grp),
            "performance": p_yr.to_dict(),
        }
    with open(exp_dir / "s1_breakout_year_by_year.json", "w", encoding="utf-8") as f:
        json.dump(annual_s1, f, indent=2)

    print("\n[5/5] Stage 4A Protocol 2.0 Strategy Research completed successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
