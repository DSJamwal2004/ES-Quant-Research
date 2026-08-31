"""
scripts/build_app_artifacts.py
==============================
Serialization and Publishing Layer for Vercel/Next.js Application Deployment.

Purpose:
--------
Compiles existing, authoritative quantitative research experiment outputs into
lightweight, precomputed, read-only JSON artifacts for the web application API layer.

Guarantees:
-----------
- NO model retraining
- NO parameter optimization
- NO research re-execution or modifications
- NO holdout recomputation (final holdout results are copied immutably)
- Full isolation of heavy historical datasets from the Vercel deployment bundle
"""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_json(filepath: Path) -> dict[str, Any]:
    if not filepath.exists():
        raise FileNotFoundError(f"Required research artifact missing: {filepath}")
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(data: Any, filepath: Path) -> None:
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def main() -> int:
    print("=" * 68)
    print("  ES-Quant-Research — Building Vercel Application Artifacts")
    print("=" * 68)

    artifacts_dir = PROJECT_ROOT / "artifacts"
    app_data_dir = PROJECT_ROOT / "app" / "api" / "data"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    app_data_dir.mkdir(parents=True, exist_ok=True)

    # 1. Load Authoritative Source Artifacts
    exp4d_dir = PROJECT_ROOT / "experiments" / "stage4d"
    exp5_dir = PROJECT_ROOT / "experiments" / "stage5"
    exp4c_dir = PROJECT_ROOT / "experiments" / "stage4c"

    frozen_spec = load_json(exp4d_dir / "final_frozen_system_spec.json")
    holdout_results = load_json(exp5_dir / "final_holdout_results.json")
    holdout_access = load_json(exp5_dir / "final_holdout_access.json")
    sizing_audit = load_json(exp4d_dir / "position_sizing_audit.json")
    friction_stress = load_json(exp4d_dir / "friction_slippage_stress.json")
    perturbation = load_json(exp4d_dir / "lookback_tbm_perturbation.json")
    regime_stress = load_json(exp4d_dir / "regime_stress_analysis.json")
    annual_stability = load_json(exp4d_dir / "annual_stability_2009_2024.json")
    monte_carlo = load_json(exp4d_dir / "monte_carlo_bootstrap.json")

    # 2. Build artifacts/overview.json
    overview = {
        "project_name": "ES-Quant-Research",
        "market": "E-mini S&P 500 Futures (ES)",
        "protocol_version": "2.0.0",
        "status": "RESEARCH_COMPLETED",
        "authoritative_verdict": {
            "category": "CATEGORY B — INCONCLUSIVE",
            "summary": "Protocol 2.0 successfully prevented catastrophic mean-reversion bleed (-10.06% holdout loss avoided), achieving -0.25% return and 0% MaxDD on the holdout. However, the final holdout produced only N=2 executed trades, making the isolated sample size statistically inconclusive.",
            "lifecycle_performance_2020_2026": {
                "total_trades": 47,
                "win_rate": 0.7447,
                "cumulative_return": 0.4728,
                "sharpe_ratio": 2.85,
                "max_drawdown": 0.0429,
                "profit_factor": 4.82,
            },
        },
        "system_summary": {
            "primary_strategy": "20-Day Donchian Trend Breakout",
            "meta_model": "Random Forest Classifier (100 shallow trees, depth 3)",
            "features": "13 Frozen Tier-A Technical Features",
            "decision_threshold": 0.50,
            "risk_sizing": "12.5% Volatility Target (1 ES contract on $100k equity)",
            "transaction_costs": "Base $16.20 / Conservative $28.70 per trade",
        },
        "partitions": {
            "train": "2009-05-01 to 2019-12-31",
            "development": "2020-01-01 to 2022-12-31",
            "validation": "2023-01-01 to 2024-12-31",
            "final_holdout": "2025-01-01 to 2026-08-25 (CLOSED)",
        },
    }

    # 3. Build artifacts/research_history.json
    research_history = {
        "stages": [
            {
                "stage": "Stage 0 & 1",
                "title": "Environment, Data Engineering & Verification",
                "milestone": "Canonical continuous daily ES dataset constructed (4,375 sessions across 2009-2026). Data quality contracts and validation suite verified.",
            },
            {
                "stage": "Stage 2A-2E",
                "title": "Deterministic Features & Research Protocol 1.0 Freeze",
                "milestone": "Engineered 42 features across trend, momentum, volatility, and volume. Standardized side-conditioned Triple-Barrier labeling and temporal partitions.",
            },
            {
                "stage": "Stage 3A-3D",
                "title": "Protocol 1.0 ML Baselines & Regime Stress Audit",
                "milestone": "Evaluated Logistic, RF, and XGBoost on fixed Bollinger 20/2.0 strategy. Proved that Bollinger mean-reversion hypothesis is structurally flawed on daily ES futures (-28.4% in-sample return, persistent negative drift). Protocol 1.0 formally closed.",
            },
            {
                "stage": "Stage 4A & 4A.5",
                "title": "Protocol 2.0 Primary Strategy Research & Selection Audit",
                "milestone": "Evaluated 5 alternative strategy hypotheses on Train+Dev only. Discovered that 20-Day Donchian Breakout provides standalone positive expectancy (+95.1% return, Sharpe 1.07, 56.8% win rate). Proved parameter invariance across lookbacks 10d to 50d. Protocol 2.0 frozen.",
            },
            {
                "stage": "Stage 4B",
                "title": "Protocol 2.0 Meta-Labeling & ML Baselines",
                "milestone": "Random Forest meta-model pruned 11 bad trades on Validation (2023-2024), lifting win rate from 50.0% to 66.7% and converting negative baseline (-0.88%) into positive return (+2.68%).",
                "provenance_note": "The +2.68% above is this stage's own interim figure, measured before Stage 4C's volatility-targeted position sizing existed. Once sizing was frozen, the same 15 selected trades / 66.7% win rate carried a Validation return of +4.96% (Base) / +4.92% (Conservative) \u2014 see the Validation section for the authoritative, final figure.",
            },
            {
                "stage": "Stage 4C",
                "title": "Probability Calibration, Thresholding & Volatility Sizing",
                "milestone": "Derived analytical break-even probability P*=45.44%. Froze tau=0.50 threshold and 12.5% volatility-targeted position sizing.",
            },
            {
                "stage": "Stage 4D",
                "title": "Multi-Regime Stress Testing & Sizing Dimensional Audit",
                "milestone": "Corrected position sizing math into executable integer ES contracts. Proved resilience under 3-tick slippage ($53.70/trade) and confirmed regime stability across all volatility/yield curve states.",
            },
            {
                "stage": "Stage 5",
                "title": "Final Out-of-Sample Holdout Evaluation (One-Time Read)",
                "milestone": "Single authoritative evaluation on 2025-2026 holdout. Prevented Protocol 1.0's -10.06% drawdown (-0.25% return, 0% MaxDD). Classified as Category B Inconclusive due to N=2 trade count. Research permanently frozen.",
            },
        ]
    }

    # 4. Save and Synchronize Artifacts
    artifact_files = {
        "overview.json": overview,
        "research_history.json": research_history,
        "strategy_results.json": perturbation["lookback_perturbation"],
        "model_results.json": load_json(exp4c_dir / "threshold_sensitivity.json") if (exp4c_dir / "threshold_sensitivity.json").exists() else {},
        "validation_results.json": load_json(exp4c_dir / "validation_final_system.json") if (exp4c_dir / "validation_final_system.json").exists() else {},
        "holdout_results.json": holdout_results,
        "holdout_access.json": holdout_access,
        "risk_results.json": sizing_audit,
        "friction_stress.json": friction_stress,
        "stress_test_results.json": {
            "monte_carlo_drawdowns": monte_carlo,
            "regime_breakdowns": regime_stress,
            "annual_stability": annual_stability,
            "lookback_perturbations": perturbation["lookback_perturbation"],
            "tbm_perturbations": perturbation["tbm_perturbation"],
        },
        "feature_metadata.json": {
            "version": "2.0.0",
            "tier_a_features_count": 13,
            "features": [
                {"name": "return_1d", "category": "returns", "formula": "Close[t]/Close[t-1] - 1", "description": "1-day simple return"},
                {"name": "return_5d", "category": "momentum", "formula": "Close[t]/Close[t-5] - 1", "description": "5-day price momentum"},
                {"name": "return_20d", "category": "momentum", "formula": "Close[t]/Close[t-20] - 1", "description": "20-day price momentum"},
                {"name": "dist_sma_20", "category": "trend", "formula": "(Close - SMA_20)/SMA_20", "description": "Distance from 20-day mean"},
                {"name": "dist_sma_50", "category": "trend", "formula": "(Close - SMA_50)/SMA_50", "description": "Distance from 50-day mean"},
                {"name": "bb_pct_b", "category": "bollinger", "formula": "(Close - Lower)/(Upper - Lower)", "description": "Bollinger %B relative position"},
                {"name": "bb_bandwidth", "category": "bollinger", "formula": "(Upper - Lower)/Middle", "description": "Bollinger bandwidth squeeze"},
                {"name": "rsi_14", "category": "oscillator", "formula": "Wilder smoothed RSI_14", "description": "14-day Relative Strength Index"},
                {"name": "macd_hist", "category": "momentum", "formula": "MACD_12_26 - Signal_9", "description": "MACD momentum histogram"},
                {"name": "vol_realized_20d", "category": "volatility", "formula": "20d std of log returns", "description": "Realized daily price volatility"},
                {"name": "vol_ewma_annualized", "category": "volatility", "formula": "EWMA lambda=0.94 annualized", "description": "RiskMetrics responsive volatility"},
                {"name": "natr_14", "category": "volatility", "formula": "ATR_14 / Close * 100", "description": "Normalized Average True Range"},
                {"name": "vol_ratio_20", "category": "volume", "formula": "Volume / SMA_20(Volume)", "description": "Relative volume participation"},
            ],
        },
        "model_metadata.json": frozen_spec,
        "candidates.json": load_json(PROJECT_ROOT / "experiments/productization/candidate_explorer.json")
        if (PROJECT_ROOT / "experiments/productization/candidate_explorer.json").exists() else {},
        "trade_replay.json": load_json(PROJECT_ROOT / "experiments/productization/trade_replay_windows.json")
        if (PROJECT_ROOT / "experiments/productization/trade_replay_windows.json").exists() else {},
    }

    for name, data in artifact_files.items():
        save_json(data, artifacts_dir / name)
        save_json(data, app_data_dir / name)

    print(f"[OK] Successfully compiled {len(artifact_files)} read-only artifacts into:")
    print(f"     1. {artifacts_dir}")
    print(f"     2. {app_data_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
