"""
scripts/summarize_stage3a.py
============================
Summarizes Stage 3A ML Baseline and Economic backtest results.
"""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
exp_dir = PROJECT_ROOT / "experiments" / "stage3a"

e0 = json.load(open(exp_dir / "e0_baseline.json", "r", encoding="utf-8"))
e1 = json.load(open(exp_dir / "e1_logistic_regression.json", "r", encoding="utf-8"))
e2 = json.load(open(exp_dir / "e2_random_forest.json", "r", encoding="utf-8"))
e3 = json.load(open(exp_dir / "e3_xgboost.json", "r", encoding="utf-8"))

print("=== VALIDATION SET ML COMPARISON (2023-2024, 60 Trades) ===")
print("%-20s | %-9s | %-7s | %-8s | %-8s | %-10s | %-8s | %-6s" % (
    "Model", "Log-Loss", "Brier", "PR-AUC", "ROC-AUC", "Precision", "Recall", "F1"
))
print("-" * 88)
for m_name, res in [("Logistic (E1)", e1), ("Random Forest (E2)", e2), ("XGBoost (E3)", e3)]:
    ml = res["validation_ml_metrics"]
    print("%-20s | %9.4f | %7.4f | %8.4f | %8.4f | %10.4f | %8.4f | %6.4f" % (
        m_name, ml["log_loss"], ml["brier_score"], ml["pr_auc"], ml["roc_auc"], ml["precision"], ml["recall"], ml["f1_score"]
    ))

print("\n=== VALIDATION SET ECONOMIC COMPARISON (BASE FRICTION: $16.20/trade) ===")
print("%-22s | %-7s | %-8s | %-10s | %-10s | %-10s | %-8s | %-8s" % (
    "Strategy", "Trades", "WinRate", "ProfitFac", "CumReturn", "AnnReturn", "Sharpe", "MaxDD"
))
print("-" * 96)
e0_val = e0["VALIDATION (2023-2024)"]["base_friction"]
print("%-22s | %7d | %7.2f%% | %10.4f | %9.2f%% | %9.2f%% | %8.4f | %7.2f%%" % (
    "Bollinger E0 (All)", e0_val["trades_taken"], e0_val["win_rate"]*100, e0_val["profit_factor"],
    e0_val["cumulative_return"]*100, e0_val["annualized_return"]*100, e0_val["sharpe_ratio"], e0_val["max_drawdown"]*100
))
for m_name, res in [("+ Logistic E1", e1), ("+ Random Forest E2", e2), ("+ XGBoost E3", e3)]:
    ec = res["validation_economic_base"]
    print("%-22s | %7d | %7.2f%% | %10.4f | %9.2f%% | %9.2f%% | %8.4f | %7.2f%%" % (
        m_name, ec["trades_taken"], ec["win_rate"]*100, ec["profit_factor"],
        ec["cumulative_return"]*100, ec["annualized_return"]*100, ec["sharpe_ratio"], ec["max_drawdown"]*100
    ))

print("\n=== VALIDATION SET ECONOMIC COMPARISON (CONSERVATIVE FRICTION: $28.70/trade) ===")
print("%-22s | %-7s | %-8s | %-10s | %-10s | %-10s | %-8s | %-8s" % (
    "Strategy", "Trades", "WinRate", "ProfitFac", "CumReturn", "AnnReturn", "Sharpe", "MaxDD"
))
print("-" * 96)
e0_cons = e0["VALIDATION (2023-2024)"]["conservative_friction"]
print("%-22s | %7d | %7.2f%% | %10.4f | %9.2f%% | %9.2f%% | %8.4f | %7.2f%%" % (
    "Bollinger E0 (All)", e0_cons["trades_taken"], e0_cons["win_rate"]*100, e0_cons["profit_factor"],
    e0_cons["cumulative_return"]*100, e0_cons["annualized_return"]*100, e0_cons["sharpe_ratio"], e0_cons["max_drawdown"]*100
))
for m_name, res in [("+ Logistic E1", e1), ("+ Random Forest E2", e2), ("+ XGBoost E3", e3)]:
    ec = res["validation_economic_cons"]
    print("%-22s | %7d | %7.2f%% | %10.4f | %9.2f%% | %9.2f%% | %8.4f | %7.2f%%" % (
        m_name, ec["trades_taken"], ec["win_rate"]*100, ec["profit_factor"],
        ec["cumulative_return"]*100, ec["annualized_return"]*100, ec["sharpe_ratio"], ec["max_drawdown"]*100
    ))

print("\n=== TRAIN & DEV PERIOD E0 BASELINE SUMMARY ===")
for p_name in ["TRAIN (2009-2019)", "DEVELOPMENT (2020-2022)"]:
    b = e0[p_name]["base_friction"]
    print("%-24s: Trades=%3d, WinRate=%5.2f%%, CumReturn=%6.2f%%, Sharpe=%6.3f, MaxDD=%5.2f%%" % (
        p_name, b["trades_taken"], b["win_rate"]*100, b["cumulative_return"]*100, b["sharpe_ratio"], b["max_drawdown"]*100
    ))
