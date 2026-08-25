"""
src.evaluation — Quantitative backtest evaluation metrics and statistical testing.
"""

from src.evaluation.metrics import (
    PerformanceReport,
    compute_cumulative_return,
    compute_max_drawdown,
    compute_win_rate,
    compute_profit_factor,
    evaluate_trading_performance,
)

__all__ = [
    "PerformanceReport",
    "compute_cumulative_return",
    "compute_max_drawdown",
    "compute_win_rate",
    "compute_profit_factor",
    "evaluate_trading_performance",
]
