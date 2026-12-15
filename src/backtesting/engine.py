"""
src.backtesting.engine
======================
LEGACY trade-sequence evaluator used by the Stage 3-5 scripts. It compounds per-trade
price returns and therefore is NOT a portfolio backtest. New research must use
``src.backtesting.portfolio`` (daily mark-to-market, single position, integer contracts).
Fixed 2026-12-14: drawdown includes initial equity; undefined ratios are NaN.

Deterministic Economic Backtesting & Performance Evaluation Engine for Futures Trading.

Computes trade-by-trade and portfolio-level financial metrics with realistic CME Globex
execution frictions (commissions, exchange/NFA fees, and bid-ask slippage).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence
import numpy as np
import pandas as pd


@dataclass(frozen=True)
class FrictionConfig:
    """Transaction cost parameters for CME E-mini S&P 500 (ES) futures."""
    name: str = "base"
    commission_roundturn_usd: float = 1.00      # $0.50 per side
    exchange_fees_usd: float = 2.70             # $1.35 per side
    slippage_ticks: float = 0.50                # 0.25 tick entry + 0.25 tick exit
    tick_size: float = 0.25                     # 0.25 index points
    point_value: float = 50.0                   # $50 per index point

    @property
    def total_cost_usd(self) -> float:
        slippage_cost = self.slippage_ticks * self.tick_size * self.point_value
        return self.commission_roundturn_usd + self.exchange_fees_usd + slippage_cost

    @property
    def total_cost_points(self) -> float:
        return self.total_cost_usd / self.point_value


# Standard friction tiers from Master Research Protocol
BASE_FRICTION = FrictionConfig(
    name="base",
    commission_roundturn_usd=1.00,
    exchange_fees_usd=2.70,
    slippage_ticks=0.50,  # 0.25 tick per side = $12.50
)  # Total = $16.20 / trade ($0.324 ES pts)

CONSERVATIVE_FRICTION = FrictionConfig(
    name="conservative",
    commission_roundturn_usd=1.00,
    exchange_fees_usd=2.70,
    slippage_ticks=1.00,  # 0.50 tick per side = $25.00
)  # Total = $28.70 / trade ($0.574 ES pts)


@dataclass
class BacktestMetrics:
    """Financial and statistical performance summary."""
    total_trades: int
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
            "total_trades": self.total_trades,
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


def compute_performance_metrics(
    trade_returns: Sequence[float],
    total_trades_count: int,
    n_sessions: int = 252,
    friction: FrictionConfig = BASE_FRICTION,
    entry_prices: Sequence[float] | None = None,
) -> BacktestMetrics:
    """Calculate standard portfolio backtest performance metrics.

    Parameters
    ----------
    trade_returns : Sequence[float]
        Sequence of percentage returns for executed trades (e.g. 0.015 for +1.5%).
    total_trades_count : int
        Total candidate trade signals generated before any filtering.
    n_sessions : int
        Total calendar/trading sessions in the backtest evaluation period.
    friction : FrictionConfig
        Transaction cost parameters.
    entry_prices : Sequence[float], optional
        Entry price for each executed trade to compute exact friction drag.
    """
    n_taken = len(trade_returns)
    filter_rate = 1.0 - (n_taken / total_trades_count) if total_trades_count > 0 else 0.0

    if n_taken == 0:
        return BacktestMetrics(
            total_trades=total_trades_count,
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

    returns = np.array(trade_returns, dtype=float)

    # Friction deduction
    if entry_prices is not None and len(entry_prices) == n_taken:
        cost_bps = (friction.total_cost_points / np.array(entry_prices)) * 10_000
        cost_pct = cost_bps / 10_000
    else:
        avg_price = 3000.0  # approximate representative ES price if unsupplied
        cost_pct = np.full(n_taken, friction.total_cost_points / avg_price)
        cost_bps = cost_pct * 10_000

    net_returns = returns - cost_pct

    # Win rate & Profit factor
    wins = net_returns[net_returns > 0]
    losses = net_returns[net_returns < 0]
    win_rate = len(wins) / n_taken if n_taken > 0 else 0.0
    gross_profits = wins.sum() if len(wins) > 0 else 0.0
    gross_losses = float(np.abs(losses.sum())) if len(losses) > 0 else 0.0
    # Fix (audit H-3): undefined without losing trades (was ~1e9 sentinel).
    profit_factor = float(gross_profits / gross_losses) if gross_losses > 0 else float("nan")

    # Cumulative equity curve
    equity_curve = np.cumprod(1.0 + net_returns)
    cumulative_return = float(equity_curve[-1] - 1.0)

    # Annualization
    years = max(n_sessions / 252.0, 0.1)
    if cumulative_return > -1.0:
        annualized_return = float((1.0 + cumulative_return) ** (1.0 / years) - 1.0)
    else:
        annualized_return = -1.0

    # Volatility & Ratios
    trade_vol = float(np.std(net_returns, ddof=1)) if n_taken > 1 else 0.0
    annualized_vol = trade_vol * np.sqrt(n_taken / years) if years > 0 else 0.0

    sharpe_ratio = (annualized_return / annualized_vol) if annualized_vol > 0 else 0.0

    # Downside deviation for Sortino
    downside_returns = np.minimum(0.0, net_returns)
    downside_vol = float(np.std(downside_returns, ddof=1) * np.sqrt(n_taken / years)) if n_taken > 1 else 0.0
    sortino_ratio = (annualized_return / downside_vol) if downside_vol > 1e-15 else float("nan")

    # Maximum Drawdown
    # Fix (audit H-1): include initial equity 1.0 as a peak.
    eq0 = np.concatenate([[1.0], equity_curve])
    running_max = np.maximum.accumulate(eq0)
    drawdowns = (eq0 - running_max) / running_max
    max_drawdown = float(np.abs(np.min(drawdowns))) if len(drawdowns) > 0 else 0.0

    calmar_ratio = (annualized_return / max_drawdown) if max_drawdown > 0 else 0.0
    avg_trade_bps = float(np.mean(net_returns) * 10_000)
    total_cost_bps = float(np.sum(cost_bps))

    return BacktestMetrics(
        total_trades=total_trades_count,
        trades_taken=n_taken,
        filter_rate=filter_rate,
        win_rate=win_rate,
        profit_factor=profit_factor,
        cumulative_return=cumulative_return,
        annualized_return=annualized_return,
        annualized_volatility=annualized_vol,
        sharpe_ratio=sharpe_ratio,
        sortino_ratio=sortino_ratio,
        max_drawdown=max_drawdown,
        calmar_ratio=calmar_ratio,
        avg_trade_return_bps=avg_trade_bps,
        total_cost_drag_bps=total_cost_bps,
    )
