"""
src.backtesting.portfolio
=========================
Daily mark-to-market, single-position futures backtester for the Protocol 2 design
(Donchian breakout entries, triple-barrier exits, integer-contract volatility sizing).

Execution contract (no look-ahead):
  * Signal s_t is decided with data up to and including Close[t].
  * Position size is decided at Close[t] from Close[t] and sigma_t (20d daily stdev of
    log returns known at t), using equity marked at Close[t].
  * Entry fills at Open[t+1] plus adverse slippage.
  * Barriers are set at entry from the actual fill and sigma_t:
        long : target = fill*(1 + pt*sigma_t), stop = fill*(1 - sl*sigma_t)
        short: target = fill*(1 - pt*sigma_t), stop = fill*(1 + sl*sigma_t)
  * Exit checks, for each bar j from the entry bar to entry + horizon - 1:
        - On bars after the entry bar, if the OPEN is already beyond a barrier, fill at
          the open (gap-aware; stops gapping through fill worse than the barrier).
        - Otherwise, if High/Low touch both barriers in the same bar, assume the stop
          was hit first (conservative, matches the labeling policy).
        - Otherwise fill at the touched barrier.
        - If neither is touched by the last horizon bar, exit at that bar's Close.
    Adverse slippage is applied to every exit fill.
  * Exactly one position at a time; signals while a position is open are skipped
    (counted in diagnostics). A position closed on day j may be followed by an entry
    at Open[j+1] if Close[j] produces a signal.
  * Costs: commission + exchange fees per contract per side, charged at each fill.
  * Equity is marked to market at every Close.

Benchmark: buy-and-hold ES with notional equal to initial capital, close-to-close.
Note: percentage returns are only meaningful on *ratio*-adjusted or unadjusted data;
absolute (difference) back-adjusted series distort percentage returns.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Callable, Literal

import numpy as np
import pandas as pd

from src.evaluation.performance import (
    MetricSet,
    equity_metrics,
    exposure_and_turnover,
    relative_metrics,
    simple_returns,
    trade_metrics,
)

ApproveFn = Callable[[int, int], tuple[bool, float | None, str]]
"""approve(signal_index, side) -> (take, probability or None, reason)."""


@dataclass(frozen=True)
class CostModel:
    point_value: float = 50.0
    tick_size: float = 0.25
    commission_per_side: float = 0.50     # USD per contract per side
    fees_per_side: float = 1.35           # exchange + NFA, USD per contract per side
    slippage_ticks_per_side: float = 0.25 # expected adverse ticks per fill (base tier)

    @property
    def slippage_points(self) -> float:
        return self.slippage_ticks_per_side * self.tick_size

    @property
    def fixed_cost_per_side(self) -> float:
        return self.commission_per_side + self.fees_per_side

    def roundturn_usd_per_contract(self) -> float:
        return 2 * (self.fixed_cost_per_side + self.slippage_points * self.point_value)


@dataclass(frozen=True)
class SizingConfig:
    mode: Literal["vol_target", "fixed"] = "vol_target"
    target_annual_vol: float = 0.125
    fixed_contracts: int = 1
    min_contracts: int = 1
    max_contracts: int = 2
    base: Literal["equity", "initial"] = "equity"


@dataclass(frozen=True)
class StrategyConfig:
    lookback: int = 20
    allow_long: bool = True
    allow_short: bool = True
    profit_multiplier: float = 2.0
    stop_multiplier: float = 2.0
    horizon: int = 10
    vol_window: int = 20
    min_daily_vol: float = 0.001


@dataclass(frozen=True)
class BacktestConfig:
    strategy: StrategyConfig = field(default_factory=StrategyConfig)
    sizing: SizingConfig = field(default_factory=SizingConfig)
    costs: CostModel = field(default_factory=CostModel)
    initial_capital: float = 100_000.0
    risk_free_annual: float = 0.0
    start: str | None = None   # first session on which a *signal* may be acted on (inclusive)
    end: str | None = None     # last session included in the evaluation (inclusive)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Trade:
    signal_date: str
    entry_date: str
    exit_date: str
    side: int
    contracts: int
    entry_price: float
    exit_price: float
    target_price: float
    stop_price: float
    sigma_daily: float
    exit_reason: str          # target | stop | stop_ambiguous | gap_stop | gap_target | horizon | end_of_data
    holding_bars: int
    gross_pnl_usd: float
    costs_usd: float
    net_pnl_usd: float
    entry_notional_usd: float
    meta_probability: float | None = None


@dataclass
class BacktestResult:
    config: BacktestConfig
    dates: list[str]
    equity: np.ndarray
    benchmark_equity: np.ndarray
    position: np.ndarray        # signed contracts held at each close
    close: np.ndarray
    trades: list[Trade]
    metrics: MetricSet
    diagnostics: dict

    def equity_frame(self) -> pd.DataFrame:
        dd = 1.0 - self.equity / np.maximum.accumulate(self.equity)
        bdd = 1.0 - self.benchmark_equity / np.maximum.accumulate(self.benchmark_equity)
        return pd.DataFrame({"date": self.dates, "equity": self.equity, "benchmark": self.benchmark_equity,
                             "drawdown": dd, "benchmark_drawdown": bdd, "position": self.position,
                             "close": self.close})


def donchian_signals(high: np.ndarray, low: np.ndarray, close: np.ndarray, lookback: int) -> np.ndarray:
    """+1 if Close[t] > max(High[t-L..t-1]); -1 if Close[t] < min(Low[t-L..t-1]); else 0."""
    h = pd.Series(high).rolling(lookback).max().shift(1).to_numpy()
    lo = pd.Series(low).rolling(lookback).min().shift(1).to_numpy()
    sig = np.zeros(close.size, dtype=np.int64)
    with np.errstate(invalid="ignore"):
        sig[close > h] = 1
        sig[close < lo] = -1
    return sig


def daily_sigma(close: np.ndarray, window: int, floor: float) -> np.ndarray:
    """Rolling sample stdev of daily log returns known at Close[t], floored."""
    lr = np.diff(np.log(close), prepend=np.nan)
    s = pd.Series(lr).rolling(window).std(ddof=1).to_numpy()
    return np.where(np.isnan(s), np.nan, np.maximum(s, floor))


def size_contracts(cfg: SizingConfig, capital: float, price: float, sigma_daily: float,
                   point_value: float) -> int:
    if cfg.mode == "fixed":
        return int(cfg.fixed_contracts)
    ann = sigma_daily * np.sqrt(252.0)
    if not np.isfinite(ann) or ann <= 0 or capital <= 0:
        return 0
    n = (capital * cfg.target_annual_vol) / (price * point_value * ann)
    # floor, not round: never exceed the volatility target, then clamp
    n_int = int(np.floor(n + 1e-9))
    return int(np.clip(n_int, cfg.min_contracts, cfg.max_contracts))


def run_backtest(df: pd.DataFrame, config: BacktestConfig | None = None,
                 approve: ApproveFn | None = None) -> BacktestResult:
    """Run the single-position Donchian/triple-barrier backtest on a daily OHLC DataFrame.

    ``df`` must contain timestamp, open, high, low, close (sorted, unique timestamps).
    Indicators use the full history before ``start`` as warm-up (causal).
    """
    cfg = config or BacktestConfig()
    sc, cm = cfg.strategy, cfg.costs
    data = df.sort_values("timestamp").reset_index(drop=True)
    if data["timestamp"].duplicated().any():
        raise ValueError("Duplicate timestamps in input data.")
    ts = pd.to_datetime(data["timestamp"])
    o, h, l, c = (data[k].to_numpy(dtype=float) for k in ("open", "high", "low", "close"))
    n = c.size
    if n < sc.lookback + 3:
        raise ValueError(f"Need at least {sc.lookback + 3} bars, got {n}.")

    sig = donchian_signals(h, l, c, sc.lookback)
    sigma = daily_sigma(c, sc.vol_window, sc.min_daily_vol)

    day = ts.dt.tz_localize(None) if ts.dt.tz is not None else ts
    day = day.dt.normalize()
    i0 = 0 if cfg.start is None else int(np.searchsorted(day.to_numpy(), np.datetime64(pd.Timestamp(cfg.start))))
    i1 = n - 1 if cfg.end is None else int(np.searchsorted(day.to_numpy(), np.datetime64(pd.Timestamp(cfg.end)), side="right") - 1)
    if i1 - i0 < 2:
        raise ValueError("Evaluation window contains fewer than 3 sessions.")

    dates = [d.strftime("%Y-%m-%d") for d in day.iloc[i0:i1 + 1]]
    m = i1 - i0 + 1
    equity = np.empty(m)
    position = np.zeros(m)
    in_market = np.zeros(m, dtype=bool)  # held risk at any time during the session
    cash = cfg.initial_capital
    trades: list[Trade] = []
    diag = {"signals": 0, "signals_long": 0, "signals_short": 0, "skipped_in_position": 0,
            "skipped_side_disabled": 0, "skipped_meta_filter": 0, "skipped_zero_size": 0,
            "skipped_no_volatility": 0, "skipped_no_next_bar": 0}

    # open-position state
    side = 0
    qty = 0
    entry_px = tgt = stp = sig_t = 0.0
    entry_i = -1
    sig_i = -1
    meta_p: float | None = None
    entry_cost = 0.0
    traded_notional = 0.0
    prev_mark = 0.0  # last marked price of open position

    def close_position(j: int, px: float, reason: str) -> None:
        nonlocal cash, side, qty, prev_mark, traded_notional
        exit_cost = qty * cm.fixed_cost_per_side
        # cash already reflects MTM up to prev_mark; book the remaining move
        cash += side * qty * (px - prev_mark) * cm.point_value - exit_cost
        gross = side * qty * (px - entry_px) * cm.point_value
        traded_notional += qty * px * cm.point_value
        trades.append(Trade(
            signal_date=day.iloc[sig_i].strftime("%Y-%m-%d"), entry_date=day.iloc[entry_i].strftime("%Y-%m-%d"),
            exit_date=day.iloc[j].strftime("%Y-%m-%d"), side=side, contracts=qty,
            entry_price=round(entry_px, 4), exit_price=round(px, 4), target_price=round(tgt, 4),
            stop_price=round(stp, 4), sigma_daily=round(sig_t, 6), exit_reason=reason,
            holding_bars=j - entry_i + 1, gross_pnl_usd=round(gross, 2),
            costs_usd=round(entry_cost + exit_cost, 2), net_pnl_usd=round(gross - entry_cost - exit_cost, 2),
            entry_notional_usd=round(qty * entry_px * cm.point_value, 2), meta_probability=meta_p))
        side = 0
        qty = 0

    slip = cm.slippage_points
    pending: tuple[int, int, int, float | None] | None = None  # (signal_index, side, qty, prob)

    for k, j in enumerate(range(i0, i1 + 1)):
        # 1) Entry at the open of j from a signal decided at Close[j-1]
        if pending is not None and side == 0:
            s_i, s_side, s_qty, s_p = pending
            entry_px = o[j] + s_side * slip
            side, qty, entry_i, sig_i, meta_p = s_side, s_qty, j, s_i, s_p
            sig_t = sigma[s_i]
            tgt = entry_px * (1 + side * sc.profit_multiplier * sig_t)
            stp = entry_px * (1 - side * sc.stop_multiplier * sig_t)
            entry_cost = qty * cm.fixed_cost_per_side
            cash -= entry_cost
            traded_notional += qty * entry_px * cm.point_value
            prev_mark = entry_px
        pending = None

        # 2) Exit checks while in position
        if side != 0:
            in_market[k] = True
            last_bar = entry_i + sc.horizon - 1
            exit_px, reason = None, ""
            if j > entry_i:
                if (side == 1 and o[j] <= stp) or (side == -1 and o[j] >= stp):
                    exit_px, reason = o[j], "gap_stop"
                elif (side == 1 and o[j] >= tgt) or (side == -1 and o[j] <= tgt):
                    exit_px, reason = o[j], "gap_target"
            if exit_px is None:
                hit_t = h[j] >= tgt if side == 1 else l[j] <= tgt
                hit_s = l[j] <= stp if side == 1 else h[j] >= stp
                if hit_t and hit_s:
                    exit_px, reason = stp, "stop_ambiguous"
                elif hit_s:
                    exit_px, reason = stp, "stop"
                elif hit_t:
                    exit_px, reason = tgt, "target"
                elif j >= last_bar:
                    exit_px, reason = c[j], "horizon"
            if exit_px is not None:
                close_position(j, exit_px - side * slip, reason)

        # 3) Mark to market at Close[j]
        if side != 0:
            cash += side * qty * (c[j] - prev_mark) * cm.point_value
            prev_mark = c[j]
        equity[k] = cash
        position[k] = side * qty

        # 4) Decide at Close[j] for entry at Open[j+1]
        s = int(sig[j])
        if s != 0:
            diag["signals"] += 1
            diag["signals_long" if s == 1 else "signals_short"] += 1
            if side != 0:
                diag["skipped_in_position"] += 1
            elif (s == 1 and not sc.allow_long) or (s == -1 and not sc.allow_short):
                diag["skipped_side_disabled"] += 1
            elif not np.isfinite(sigma[j]):
                diag["skipped_no_volatility"] += 1
            elif j + 1 > i1:
                diag["skipped_no_next_bar"] += 1
            else:
                take, prob, _ = (True, None, "") if approve is None else approve(j, s)
                if not take:
                    diag["skipped_meta_filter"] += 1
                else:
                    base = cash if cfg.sizing.base == "equity" else cfg.initial_capital
                    q = size_contracts(cfg.sizing, base, c[j], sigma[j], cm.point_value)
                    if q <= 0:
                        diag["skipped_zero_size"] += 1
                    else:
                        pending = (j, s, q, prob)

    if side != 0:
        # Position still open at the end of the window: liquidate at the final close
        # (already marked; close_position books slippage + exit fees) for reporting.
        close_position(i1, c[i1] - side * slip, "end_of_data")
        equity[-1] = cash

    bench = cfg.initial_capital * c[i0:i1 + 1] / c[i0]
    metrics = MetricSet()
    metrics.merge(equity_metrics(equity, cfg.risk_free_annual))
    pnl = [t.net_pnl_usd for t in trades]
    metrics.merge(trade_metrics(pnl, [t.holding_bars for t in trades], [t.entry_notional_usd for t in trades]))
    metrics.merge(exposure_and_turnover(in_market.astype(float), traded_notional, float(np.mean(equity)), m - 1))
    metrics.merge(relative_metrics(simple_returns(equity), simple_returns(bench)))
    metrics.merge(equity_metrics(bench, cfg.risk_free_annual), prefix="benchmark_")
    metrics.values["total_costs_usd"] = round(float(sum(t.costs_usd for t in trades)), 2)
    metrics.values["slippage_usd_est"] = round(float(sum(2 * t.contracts * slip * cm.point_value for t in trades)), 2)

    reasons: dict[str, int] = {}
    for t in trades:
        reasons[t.exit_reason] = reasons.get(t.exit_reason, 0) + 1
    diag["exit_reasons"] = reasons
    diag["evaluation_start"] = dates[0]
    diag["evaluation_end"] = dates[-1]
    diag["warmup_bars_before_start"] = int(i0)

    return BacktestResult(config=cfg, dates=dates, equity=equity, benchmark_equity=bench,
                          position=position, close=c[i0:i1 + 1], trades=trades, metrics=metrics,
                          diagnostics=diag)
