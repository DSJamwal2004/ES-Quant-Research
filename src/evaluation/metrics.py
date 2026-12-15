"""
src.evaluation.metrics
======================
LEGACY trade-sequence metrics, kept for reproducing the Stage 3-5 experiment scripts.
New code must use ``src.evaluation.performance`` (daily mark-to-market equity).
Fixed 2026-12-14: drawdown now includes initial equity; undefined Sortino / profit
factor are NaN (serialised as null) instead of fabricated values.

Authoritative Performance Evaluation Metrics and Financial Statistics Suite.

Provides standardized, vectorized calculations for:
  - Cumulative Net Return
  - Annualized Return & Volatility
  - Sharpe, Sortino, and Calmar Ratios
  - Maximum Drawdown (Peak-to-Trough)
  - Win Rate & Profit Factor
  - Cost & Slippage Drag (Basis Points)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence
import numpy as np
import pandas as pd


@dataclass(frozen=True)
class PerformanceReport:
    """Consolidated financial and statistical performance summary."""
    total_candidates: int
    trades_taken: int
    filter_rate: float
    win_rate: float
    profit_factor: float
    cumulative_return: float
    annualized_return: float
    annualized_volatility: float
    sharpe_ratio: float
    sortino_ratio: float
    max_drawdown: float
    calmar_ratio: float
    avg_trade_return_bps: float
    total_cost_drag_bps: float

    def to_dict(self) -> dict[str, float | int | None]:
        def _r(x: float, nd: int) -> float | None:
            return None if not np.isfinite(x) else round(x, nd)
        return {k: (v if not isinstance(v, float) else _r(v, 2 if k.endswith("_bps") else 4))
                for k, v in self._raw().items()}

    def _raw(self) -> dict[str, float | int]:
        return {
            "total_candidates": self.total_candidates,
            "trades_taken": self.trades_taken,
            "filter_rate": round(self.filter_rate, 4),
            "win_rate": round(self.win_rate, 4),
            "profit_factor": round(self.profit_factor, 4),
            "cumulative_return": round(self.cumulative_return, 4),
            "annualized_return": round(self.annualized_return, 4),
            "annualized_volatility": round(self.annualized_volatility, 4),
            "sharpe_ratio": round(self.sharpe_ratio, 4),
            "sortino_ratio": round(self.sortino_ratio, 4),
            "max_drawdown": round(self.max_drawdown, 4),
            "calmar_ratio": round(self.calmar_ratio, 4),
            "avg_trade_return_bps": round(self.avg_trade_return_bps, 2),
            "total_cost_drag_bps": round(self.total_cost_drag_bps, 2),
        }


def compute_cumulative_return(returns: Sequence[float]) -> float:
    """Compound geometric cumulative return from a sequence of trade returns."""
    arr = np.asarray(returns, dtype=float)
    if len(arr) == 0:
        return 0.0
    return float(np.prod(1.0 + arr) - 1.0)


def compute_max_drawdown(returns: Sequence[float]) -> float:
    """Compute peak-to-trough maximum drawdown from return sequence."""
    arr = np.asarray(returns, dtype=float)
    if len(arr) == 0:
        return 0.0
    # Fix (audit H-1): the initial equity of 1.0 is a valid peak; a losing first
    # trade is a drawdown.
    equity = np.concatenate([[1.0], np.cumprod(1.0 + arr)])
    peak = np.maximum.accumulate(equity)
    dd = (equity - peak) / peak
    return float(abs(np.min(dd)))


def compute_win_rate(returns: Sequence[float]) -> float:
    """Fraction of strictly positive return trades."""
    arr = np.asarray(returns, dtype=float)
    if len(arr) == 0:
        return 0.0
    return float(np.mean(arr > 0.0))


def compute_profit_factor(returns: Sequence[float]) -> float:
    """Ratio of gross winning returns to gross losing returns."""
    arr = np.asarray(returns, dtype=float)
    if len(arr) == 0:
        return 0.0
    wins = arr[arr > 0]
    losses = arr[arr < 0]
    gross_win = float(np.sum(wins))
    gross_loss = float(abs(np.sum(losses)))
    if gross_loss == 0.0:
        # Fix (audit H-3): undefined, not a 100.0 sentinel.
        return float("nan")
    return float(gross_win / gross_loss)


def evaluate_trading_performance(
    trade_returns: Sequence[float],
    total_candidates: int,
    n_sessions: int = 252,
    friction_cost_usd_per_trade: float = 16.20,
    entry_prices: Sequence[float] | None = None,
) -> PerformanceReport:
    """
    Evaluate trading performance metrics with institutional CME Globex friction drag.

    Parameters
    ----------
    trade_returns : Sequence[float]
        Raw percentage returns per executed trade.
    total_candidates : int
        Total candidate trade signals generated prior to filtering.
    n_sessions : int, default 252
        Total calendar sessions in the backtest partition.
    friction_cost_usd_per_trade : float, default 16.20
        Total roundturn friction in dollars.
    entry_prices : Sequence[float], optional
        Entry price for each trade to calculate precise friction drag.
    """
    n_taken = len(trade_returns)
    filter_rate = 1.0 - (n_taken / total_candidates) if total_candidates > 0 else 0.0

    if n_taken == 0:
        return PerformanceReport(
            total_candidates=total_candidates,
            trades_taken=0,
            filter_rate=1.0,
            win_rate=0.0,
            profit_factor=0.0,
            cumulative_return=0.0,
            annualized_return=0.0,
            annualized_volatility=0.0,
            sharpe_ratio=0.0,
            sortino_ratio=0.0,
            max_drawdown=0.0,
            calmar_ratio=0.0,
            avg_trade_return_bps=0.0,
            total_cost_drag_bps=0.0,
        )

    # Compute net trade returns after friction
    net_returns = []
    total_cost_bps = 0.0
    for i, r in enumerate(trade_returns):
        if entry_prices is not None and i < len(entry_prices) and entry_prices[i] > 0:
            nominal = entry_prices[i] * 50.0
            drag = friction_cost_usd_per_trade / nominal
        else:
            drag = friction_cost_usd_per_trade / (4500.0 * 50.0)  # nominal reference
        net_returns.append(r - drag)
        total_cost_bps += drag * 10000.0

    arr = np.asarray(net_returns, dtype=float)
    cum_ret = float(np.prod(1.0 + arr) - 1.0)

    # Annualization
    years = max(n_sessions / 252.0, 1.0 / 252.0)
    if cum_ret > -1.0:
        ann_ret = float((1.0 + cum_ret) ** (1.0 / years) - 1.0)
    else:
        ann_ret = -1.0

    # Trade volatility
    if len(arr) > 1:
        trades_per_year = len(arr) / years
        ann_vol = float(np.std(arr, ddof=1) * np.sqrt(trades_per_year))
        sharpe = float(ann_ret / ann_vol) if ann_vol > 1e-8 else 0.0

        downside = arr[arr < 0]
        if len(downside) > 1:
            downside_vol = float(np.std(downside, ddof=1) * np.sqrt(trades_per_year))
            sortino = float(ann_ret / downside_vol) if downside_vol > 1e-8 else 0.0
        elif len(downside) == 1:
            downside_vol = float(abs(downside[0]) * np.sqrt(trades_per_year))
            sortino = float(ann_ret / downside_vol) if downside_vol > 1e-8 else 0.0
        else:
            # Fix (audit H-2): previously fabricated as sharpe * 1.5. With no
            # losing trades the Sortino ratio is undefined.
            sortino = float("nan")
    else:
        ann_vol = 0.0
        sharpe = 0.0
        sortino = 0.0

    max_dd = compute_max_drawdown(arr)
    calmar = float(ann_ret / max_dd) if max_dd > 1e-8 else 0.0
    win_rate = compute_win_rate(arr)
    pf = compute_profit_factor(arr)
    avg_trade_bps = float(np.mean(arr) * 10000.0)

    return PerformanceReport(
        total_candidates=total_candidates,
        trades_taken=n_taken,
        filter_rate=filter_rate,
        win_rate=win_rate,
        profit_factor=pf,
        cumulative_return=cum_ret,
        annualized_return=ann_ret,
        annualized_volatility=ann_vol,
        sharpe_ratio=sharpe,
        sortino_ratio=sortino,
        max_drawdown=max_dd,
        calmar_ratio=calmar,
        avg_trade_return_bps=avg_trade_bps,
        total_cost_drag_bps=total_cost_bps,
    )
