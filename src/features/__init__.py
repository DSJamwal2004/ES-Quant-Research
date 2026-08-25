"""
src.features — Deterministic feature engineering and signal generation package.
"""

from src.features.returns import (
    compute_simple_returns,
    compute_log_returns,
    add_return_features,
)
from src.features.technical import (
    compute_sma,
    compute_ema,
    compute_price_distance,
    compute_bollinger_bands,
    compute_rsi,
    compute_macd,
    generate_technical_features,
)
from src.features.volatility import (
    compute_rolling_std,
    compute_ewma_volatility,
    compute_parkinson_volatility,
    compute_true_range,
    compute_atr,
    add_volatility_features,
)
from src.features.signals import (
    generate_bollinger_signals,
    add_baseline_signals,
)

__all__ = [
    "compute_simple_returns",
    "compute_log_returns",
    "add_return_features",
    "compute_sma",
    "compute_ema",
    "compute_price_distance",
    "compute_bollinger_bands",
    "compute_rsi",
    "compute_macd",
    "generate_technical_features",
    "compute_rolling_std",
    "compute_ewma_volatility",
    "compute_parkinson_volatility",
    "compute_true_range",
    "compute_atr",
    "add_volatility_features",
    "generate_bollinger_signals",
    "add_baseline_signals",
]
