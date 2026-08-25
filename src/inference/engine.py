"""
src.inference.engine
====================
Authoritative Historical Research Inference Engine for Protocol 2.0.

Provides clean, structured interfaces for historical quantitative research evaluation,
trade scoring, signal auditing, and position risk simulation.

Note:
-----
This module implements HISTORICAL RESEARCH INFERENCE SEMANTICS ONLY.
It is designed for deterministic out-of-sample backtesting, trade auditing, and research visualization.
It does not contain live order-routing or real-time exchange connectivity.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence
import numpy as np
import pandas as pd

from src.features.tier_a import TIER_A_FEATURE_NAMES, compute_tier_a_features, get_tier_a_feature_names
from src.models.frozen_model import FrozenRandomForestMetaModel
from src.risk.sizing import PositionSizingResult, calculate_position_size
from src.strategy.donchian import generate_donchian_signals


@dataclass(frozen=True)
class HistoricalTradeEvaluation:
    """Evaluation result for a historical candidate breakout observation."""
    signal_timestamp: str
    signal_side: int                     # +1 (LONG) | -1 (SHORT) | 0 (FLAT)
    entry_price: float
    predicted_probability: float
    decision_threshold: float
    take_trade: bool                     # True if P >= 0.50
    integer_contracts: int
    profit_barrier: float
    stop_barrier: float
    base_friction_usd: float
    conservative_friction_usd: float


class HistoricalResearchInferenceEngine:
    """Historical Research Inference Engine for Protocol 2.0."""

    def __init__(self, model: FrozenRandomForestMetaModel | None = None) -> None:
        self.model = model
        self.feature_names = get_tier_a_feature_names()

    def score_historical_candidate(
        self,
        features: dict[str, float] | pd.Series,
        threshold: float = 0.50,
    ) -> dict[str, Any]:
        """
        Score an individual historical feature observation with the frozen meta-model.

        Parameters
        ----------
        features : dict or pd.Series
            Observation containing the 13 Tier-A features.
        threshold : float, default 0.50
            Decision threshold.

        Returns
        -------
        dict
            Predicted probability, threshold, and binary decision.
        """
        if self.model is None or not self.model.is_fitted:
            raise RuntimeError("Inference engine requires a fitted FrozenRandomForestMetaModel.")

        return self.model.score_candidate(features, threshold=threshold)

    def evaluate_historical_snapshot(
        self,
        df_history_up_to_t: pd.DataFrame,
        threshold: float = 0.50,
    ) -> HistoricalTradeEvaluation:
        """
        Evaluate market snapshot up to session t to generate research signal and candidate scoring.

        Parameters
        ----------
        df_history_up_to_t : pd.DataFrame
            Market OHLCV DataFrame ending at session t (minimum 50 bars for indicator lookback).
        threshold : float, default 0.50

        Returns
        -------
        HistoricalTradeEvaluation
        """
        if len(df_history_up_to_t) < 50:
            raise ValueError(f"Historical snapshot requires at least 50 bars, got {len(df_history_up_to_t)}")

        # 1. Primary Strategy Signal
        signals_df = generate_donchian_signals(df_history_up_to_t)
        latest_signal = int(signals_df["donchian_signal"].iloc[-1])
        latest_close = float(df_history_up_to_t["close"].iloc[-1])
        ts_str = str(df_history_up_to_t["timestamp"].iloc[-1]) if "timestamp" in df_history_up_to_t.columns else "t"

        # 2. Features at Close[t]
        feat_df = compute_tier_a_features(df_history_up_to_t)
        latest_feats = feat_df.iloc[-1]
        daily_vol = float(latest_feats["vol_realized_20d"])

        # 3. Model Scoring if Signal != 0
        if latest_signal != 0 and self.model is not None and self.model.is_fitted:
            score = self.model.score_candidate(latest_feats, threshold=threshold)
            p = score["predicted_prob"]
            take_trade = score["take_trade"]
        else:
            p = 0.0
            take_trade = False

        # 4. Sizing & Barriers
        sizing = calculate_position_size(entry_price=latest_close, realized_vol_20d_daily=daily_vol)
        
        if latest_signal == 1:
            pt = latest_close * (1.0 + 2.0 * daily_vol)
            sl = latest_close * (1.0 - 2.0 * daily_vol)
        elif latest_signal == -1:
            pt = latest_close * (1.0 - 2.0 * daily_vol)
            sl = latest_close * (1.0 + 2.0 * daily_vol)
        else:
            pt = 0.0
            sl = 0.0

        return HistoricalTradeEvaluation(
            signal_timestamp=ts_str,
            signal_side=latest_signal,
            entry_price=latest_close,
            predicted_probability=p,
            decision_threshold=threshold,
            take_trade=take_trade,
            integer_contracts=sizing.integer_contracts if take_trade else 0,
            profit_barrier=round(pt, 2),
            stop_barrier=round(sl, 2),
            base_friction_usd=sizing.base_friction_usd,
            conservative_friction_usd=sizing.conservative_friction_usd,
        )


def score_historical_candidate(
    features: dict[str, float] | pd.Series,
    model: FrozenRandomForestMetaModel,
    threshold: float = 0.50,
) -> dict[str, Any]:
    """Convenience function to score a historical candidate trade."""
    engine = HistoricalResearchInferenceEngine(model=model)
    return engine.score_historical_candidate(features=features, threshold=threshold)
