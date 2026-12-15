"""
src.evaluation.performance
==========================
Single authoritative performance-statistics library for ES-Quant-Research.

Every portfolio statistic here is computed from a **daily mark-to-market equity
curve in USD** (not from compounded per-trade price returns). Trade statistics
are computed from realised per-trade P&L in USD.

Conventions (documented in QUANTITATIVE_AUDIT.md §6):
  * r_t = E_t / E_{t-1} - 1  (simple daily returns of account equity)
  * Annualisation factor: 252 trading sessions per year (configurable)
  * Risk-free rate: annual rate, converted to a per-period rate as rf/252
    (default 0.0 — stated on every report)
  * Max drawdown includes the initial equity E_0 as a possible peak
  * Undefined statistics are returned as ``None`` together with a reason in
    ``undefined`` — never as a sentinel number (0, 100, 1e9, ...)

Nothing here knows about strategies; inputs are plain arrays / Series.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Sequence

import numpy as np
import pandas as pd

PERIODS_PER_YEAR = 252
MIN_RETURNS_FOR_RATIOS = 2          # absolute minimum to compute a sample std
SMALL_SAMPLE_TRADES = 30            # below this, trade stats carry a warning
SMALL_SAMPLE_DAYS = 252             # below this, annualised stats carry a warning


@dataclass
class MetricSet:
    """Container for computed values plus explicit reasons for undefined ones."""

    values: dict[str, float | int | None] = field(default_factory=dict)
    undefined: dict[str, str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    def set(self, name: str, value: float | int | None, reason_if_none: str | None = None) -> None:
        if value is None or (isinstance(value, float) and not np.isfinite(value)):
            self.values[name] = None
            self.undefined[name] = reason_if_none or "undefined"
        else:
            self.values[name] = float(value) if isinstance(value, (float, np.floating)) else value

    def merge(self, other: "MetricSet", prefix: str = "") -> None:
        for k, v in other.values.items():
            self.values[prefix + k] = v
        for k, v in other.undefined.items():
            self.undefined[prefix + k] = v
        self.warnings.extend(other.warnings)

    def to_dict(self) -> dict[str, Any]:
        return {"values": dict(self.values), "undefined": dict(self.undefined), "warnings": list(self.warnings)}


# ---------------------------------------------------------------------------
# Primitive functions (pure, tested against hand-computed references)
# ---------------------------------------------------------------------------

def simple_returns(equity: Sequence[float] | pd.Series) -> np.ndarray:
    """Simple period returns of an equity curve: E_t / E_{t-1} - 1."""
    e = np.asarray(equity, dtype=float)
    if e.size < 2:
        return np.array([], dtype=float)
    if np.any(e[:-1] <= 0):
        raise ValueError("Equity must be strictly positive to compute simple returns.")
    return e[1:] / e[:-1] - 1.0


def drawdown_series(equity: Sequence[float] | pd.Series) -> np.ndarray:
    """Drawdown at each point as a non-negative fraction of the running peak (peak includes E_0)."""
    e = np.asarray(equity, dtype=float)
    if e.size == 0:
        return np.array([], dtype=float)
    peak = np.maximum.accumulate(e)
    return 1.0 - e / peak


def max_drawdown(equity: Sequence[float] | pd.Series) -> float:
    """Maximum peak-to-trough decline (fraction, >= 0). Initial equity counts as a peak."""
    dd = drawdown_series(equity)
    return float(dd.max()) if dd.size else 0.0


def max_drawdown_duration(equity: Sequence[float] | pd.Series) -> int:
    """Longest number of periods spent below a prior peak."""
    dd = drawdown_series(equity)
    longest = cur = 0
    for x in dd:
        cur = cur + 1 if x > 1e-12 else 0
        longest = max(longest, cur)
    return int(longest)


def cagr(total_return: float, n_periods: int, periods_per_year: int = PERIODS_PER_YEAR) -> float | None:
    """Compound annual growth rate from total return over n_periods returns."""
    if n_periods < 1 or total_return <= -1.0:
        return None
    return float((1.0 + total_return) ** (periods_per_year / n_periods) - 1.0)


def sharpe_ratio(returns: Sequence[float], rf_annual: float = 0.0,
                 periods_per_year: int = PERIODS_PER_YEAR) -> float | None:
    """Annualised Sharpe: mean(r - rf_p) / std(r, ddof=1) * sqrt(P)."""
    r = np.asarray(returns, dtype=float)
    if r.size < MIN_RETURNS_FOR_RATIOS:
        return None
    ex = r - rf_annual / periods_per_year
    sd = float(np.std(ex, ddof=1))
    if sd <= 1e-15:
        return None
    return float(np.mean(ex) / sd * np.sqrt(periods_per_year))


def sortino_ratio(returns: Sequence[float], rf_annual: float = 0.0,
                  periods_per_year: int = PERIODS_PER_YEAR) -> float | None:
    """Annualised Sortino with downside deviation over *all* observations (target = rf)."""
    r = np.asarray(returns, dtype=float)
    if r.size < MIN_RETURNS_FOR_RATIOS:
        return None
    ex = r - rf_annual / periods_per_year
    dd = float(np.sqrt(np.mean(np.minimum(ex, 0.0) ** 2)))
    if dd <= 1e-15:
        return None
    return float(np.mean(ex) / dd * np.sqrt(periods_per_year))


def annualised_volatility(returns: Sequence[float], periods_per_year: int = PERIODS_PER_YEAR) -> float | None:
    r = np.asarray(returns, dtype=float)
    if r.size < MIN_RETURNS_FOR_RATIOS:
        return None
    return float(np.std(r, ddof=1) * np.sqrt(periods_per_year))


def profit_factor(pnls: Sequence[float]) -> float | None:
    """Gross profit / gross loss. Undefined when there are no losing trades."""
    p = np.asarray(pnls, dtype=float)
    gross_loss = -float(p[p < 0].sum())
    if p.size == 0 or gross_loss <= 0:
        return None
    return float(p[p > 0].sum() / gross_loss)


def historical_var_cvar(returns: Sequence[float], level: float = 0.95) -> tuple[float | None, float | None]:
    """One-period historical VaR and CVaR (expected shortfall), reported as positive loss fractions."""
    r = np.asarray(returns, dtype=float)
    if r.size < 20:
        return None, None
    q = float(np.quantile(r, 1.0 - level))
    tail = r[r <= q]
    return float(-q), float(-tail.mean()) if tail.size else None


# ---------------------------------------------------------------------------
# Composite reports
# ---------------------------------------------------------------------------

def equity_metrics(equity: pd.Series | Sequence[float], rf_annual: float = 0.0,
                   periods_per_year: int = PERIODS_PER_YEAR) -> MetricSet:
    """Portfolio statistics from a daily equity curve (USD)."""
    e = np.asarray(equity, dtype=float)
    ms = MetricSet()
    if e.size < 2:
        for k in ("total_return", "cagr", "annualised_volatility", "sharpe", "sortino",
                  "max_drawdown", "calmar", "var_95", "cvar_95"):
            ms.set(k, None, "fewer than 2 equity observations")
        return ms

    r = simple_returns(e)
    n = r.size
    total = float(e[-1] / e[0] - 1.0)
    ms.set("total_return", total)
    ms.set("cagr", cagr(total, n, periods_per_year), "equity wiped out or no returns")
    ms.set("annualised_volatility", annualised_volatility(r, periods_per_year), "fewer than 2 returns")
    ms.set("sharpe", sharpe_ratio(r, rf_annual, periods_per_year), "zero return dispersion or < 2 returns")
    ms.set("sortino", sortino_ratio(r, rf_annual, periods_per_year), "no returns below the risk-free target")
    mdd = max_drawdown(e)
    ms.set("max_drawdown", mdd)
    ms.set("max_drawdown_duration_days", max_drawdown_duration(e))
    c = ms.values.get("cagr")
    ms.set("calmar", (c / mdd) if (c is not None and mdd > 1e-12) else None,
           "no drawdown occurred" if mdd <= 1e-12 else "CAGR undefined")
    var, cvar = historical_var_cvar(r, 0.95)
    ms.set("var_95", var, "fewer than 20 daily returns")
    ms.set("cvar_95", cvar, "fewer than 20 daily returns")
    ms.set("n_days", n)
    ms.set("risk_free_annual", rf_annual)
    if n < SMALL_SAMPLE_DAYS:
        ms.warnings.append(f"Only {n} daily returns: annualised statistics are highly uncertain.")
    return ms


def trade_metrics(pnl_usd: Sequence[float], holding_bars: Sequence[int] | None = None,
                  entry_notional_usd: Sequence[float] | None = None) -> MetricSet:
    """Statistics over closed trades (realised P&L in USD, net of costs)."""
    p = np.asarray(pnl_usd, dtype=float)
    ms = MetricSet()
    n = int(p.size)
    ms.set("n_trades", n)
    if n == 0:
        for k in ("win_rate", "profit_factor", "avg_trade_pnl_usd", "median_trade_pnl_usd",
                  "avg_win_usd", "avg_loss_usd", "avg_trade_bps", "avg_holding_bars"):
            ms.set(k, None, "no closed trades")
        return ms
    wins, losses = p[p > 0], p[p < 0]
    ms.set("win_rate", float(wins.size / n))
    ms.set("profit_factor", profit_factor(p), "no losing trades")
    ms.set("avg_trade_pnl_usd", float(p.mean()))
    ms.set("median_trade_pnl_usd", float(np.median(p)))
    ms.set("avg_win_usd", float(wins.mean()) if wins.size else None, "no winning trades")
    ms.set("avg_loss_usd", float(losses.mean()) if losses.size else None, "no losing trades")
    ms.set("expectancy_usd", float(p.mean()))
    if entry_notional_usd is not None and len(entry_notional_usd) == n:
        notional = np.asarray(entry_notional_usd, dtype=float)
        ms.set("avg_trade_bps", float(np.mean(p / notional) * 1e4))
    else:
        ms.set("avg_trade_bps", None, "entry notional not supplied")
    if holding_bars is not None and len(holding_bars) == n:
        ms.set("avg_holding_bars", float(np.mean(holding_bars)))
    else:
        ms.set("avg_holding_bars", None, "holding periods not supplied")
    if n < SMALL_SAMPLE_TRADES:
        ms.warnings.append(f"Only {n} closed trades: win rate / profit factor are not statistically reliable.")
    return ms


def relative_metrics(strategy_returns: Sequence[float], benchmark_returns: Sequence[float],
                     periods_per_year: int = PERIODS_PER_YEAR) -> MetricSet:
    """Beta, annualised alpha (OLS intercept), correlation, tracking error, information ratio."""
    s = np.asarray(strategy_returns, dtype=float)
    b = np.asarray(benchmark_returns, dtype=float)
    ms = MetricSet()
    if s.size != b.size:
        raise ValueError("strategy and benchmark returns must be aligned and equal length")
    if s.size < 20 or np.std(b) <= 1e-15:
        for k in ("beta", "alpha_annual", "correlation", "tracking_error", "information_ratio"):
            ms.set(k, None, "fewer than 20 aligned returns or flat benchmark")
        return ms
    cov = np.cov(s, b, ddof=1)
    beta = float(cov[0, 1] / cov[1, 1])
    alpha = float(np.mean(s) - beta * np.mean(b)) * periods_per_year
    ms.set("beta", beta)
    ms.set("alpha_annual", alpha)
    sd_s = np.std(s, ddof=1)
    ms.set("correlation", float(cov[0, 1] / np.sqrt(cov[0, 0] * cov[1, 1])) if sd_s > 1e-15 else None,
           "strategy returns have zero dispersion")
    active = s - b
    te = float(np.std(active, ddof=1) * np.sqrt(periods_per_year))
    ms.set("tracking_error", te)
    ms.set("information_ratio", float(np.mean(active) * periods_per_year / te) if te > 1e-15 else None,
           "zero tracking error")
    return ms


def exposure_and_turnover(positions: Sequence[float], traded_notional_usd: float,
                          mean_equity_usd: float, n_days: int,
                          periods_per_year: int = PERIODS_PER_YEAR) -> MetricSet:
    """Fraction of sessions in the market and annualised notional turnover / mean equity."""
    pos = np.asarray(positions, dtype=float)
    ms = MetricSet()
    ms.set("exposure", float(np.mean(pos != 0)) if pos.size else None, "no sessions")
    if n_days > 0 and mean_equity_usd > 0:
        ms.set("annual_turnover", float(traded_notional_usd / mean_equity_usd * periods_per_year / n_days))
    else:
        ms.set("annual_turnover", None, "no sessions or non-positive equity")
    return ms


def finite_or_none(x: Any) -> Any:
    """JSON-safety helper: NaN/inf -> None."""
    if isinstance(x, (float, np.floating)) and not np.isfinite(x):
        return None
    return x


def clean_for_json(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: clean_for_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean_for_json(v) for v in obj]
    if isinstance(obj, np.generic):
        obj = obj.item()
    return finite_or_none(obj)


__all__: Iterable[str] = [
    "MetricSet", "simple_returns", "drawdown_series", "max_drawdown", "max_drawdown_duration",
    "cagr", "sharpe_ratio", "sortino_ratio", "annualised_volatility", "profit_factor",
    "historical_var_cvar", "equity_metrics", "trade_metrics", "relative_metrics",
    "exposure_and_turnover", "clean_for_json",
]
