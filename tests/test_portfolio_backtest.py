"""Known-outcome and no-look-ahead tests for src.backtesting.portfolio."""

import numpy as np
import pandas as pd
import pytest

from src.backtesting.portfolio import (
    BacktestConfig, CostModel, SizingConfig, StrategyConfig, run_backtest, size_contracts,
)

FIXED1 = SizingConfig(mode="fixed", fixed_contracts=1)
COSTS = CostModel()  # $0.50 + $1.35 per side, 0.25 tick slippage per side
SLIP = 0.25 * 0.25


def _frame(rows):
    ts = pd.bdate_range("2020-01-01", periods=len(rows), tz="America/New_York")
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"])
    df.insert(0, "timestamp", ts)
    df["volume"] = 1000
    return df


def _flat(n=30):
    return [(100.0, 101.0, 99.0, 100.0)] * n


def _sigma_at_breakout(n_flat, breakout_close, window=20):
    closes = np.array([100.0] * n_flat + [breakout_close])
    lr = np.diff(np.log(closes))[-window:]
    return max(lr.std(ddof=1), 0.001)


def test_long_target_exit_exact_pnl():
    rows = _flat() + [(100.0, 105.5, 100.0, 105.0)]           # breakout at index 30
    sigma = _sigma_at_breakout(30, 105.0)
    entry = 106.0 + SLIP
    tgt = entry * (1 + 2 * sigma)
    rows += [(106.0, 106.5, 105.5, 106.2)]                   # entry bar: no touch
    rows += [(106.3, tgt + 1.0, 106.0, 106.0)]  # target touched intrabar, close inside channel
    rows += [(106.0, 106.5, 105.5, 106.0)] * 3                # inside channel: no new signal
    cfg = BacktestConfig(strategy=StrategyConfig(), sizing=FIXED1, costs=COSTS)
    res = run_backtest(_frame(rows), cfg)
    assert len(res.trades) == 1
    t = res.trades[0]
    assert t.side == 1 and t.exit_reason == "target"
    assert t.entry_price == pytest.approx(entry)
    assert t.exit_price == pytest.approx(tgt - SLIP, abs=1e-4)
    expected_net = (tgt - SLIP - entry) * 50 - 2 * 1.85
    assert t.net_pnl_usd == pytest.approx(expected_net, abs=0.02)
    # equity identity: flat at end -> final equity = initial + sum(net pnl)
    assert res.equity[-1] == pytest.approx(100_000 + t.net_pnl_usd, abs=0.05)


def test_gap_through_stop_fills_at_open():
    rows = _flat() + [(100.0, 105.5, 100.0, 105.0)]
    sigma = _sigma_at_breakout(30, 105.0)
    entry = 106.0 + SLIP
    stp = entry * (1 - 2 * sigma)
    rows += [(106.0, 106.5, 105.5, 106.0)]
    gap_open = stp - 3.0
    rows += [(gap_open, gap_open + 0.5, gap_open - 1.0, gap_open)]
    rows += [(gap_open, gap_open, gap_open, gap_open)] * 3
    res = run_backtest(_frame(rows), BacktestConfig(sizing=FIXED1, costs=COSTS))
    t = res.trades[0]
    assert t.exit_reason == "gap_stop"
    assert t.exit_price == pytest.approx(gap_open - SLIP)
    assert t.exit_price < t.stop_price  # worse than the barrier


def test_same_bar_ambiguity_is_stop_first():
    rows = _flat() + [(100.0, 105.5, 100.0, 105.0)]
    rows += [(106.0, 200.0, 1.0, 106.0)]  # entry bar touches both barriers
    rows += [(106.0, 106.0, 106.0, 106.0)] * 3
    res = run_backtest(_frame(rows), BacktestConfig(sizing=FIXED1, costs=COSTS))
    assert res.trades[0].exit_reason == "stop_ambiguous"
    assert res.trades[0].net_pnl_usd < 0


def test_short_horizon_exit_at_close():
    rows = _flat() + [(100.0, 100.0, 95.0, 95.0)]  # close < 99 -> short
    rows += [(94.9, 95.0, 94.8, 94.9)] * 12
    cfg = BacktestConfig(strategy=StrategyConfig(horizon=10), sizing=FIXED1, costs=COSTS)
    res = run_backtest(_frame(rows), cfg)
    t = res.trades[0]
    assert t.side == -1 and t.exit_reason == "horizon" and t.holding_bars == 10
    assert t.exit_price == pytest.approx(94.9 + SLIP)


def test_single_position_no_overlap_and_short_disable():
    rng = np.random.default_rng(7)
    c = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.012, 1500)))
    o = np.r_[c[0], c[:-1]] * (1 + rng.normal(0, 0.002, c.size))
    hi = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.004, c.size)))
    lo = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.004, c.size)))
    df = _frame(list(zip(o, hi, lo, c)))
    res = run_backtest(df, BacktestConfig(costs=COSTS))
    assert len(res.trades) > 10
    for a, b in zip(res.trades, res.trades[1:]):
        assert b.entry_date > a.exit_date
    assert sum(t.net_pnl_usd for t in res.trades) == pytest.approx(res.equity[-1] - 100_000, abs=1.0)
    res_long = run_backtest(df, BacktestConfig(strategy=StrategyConfig(allow_short=False), costs=COSTS))
    assert all(t.side == 1 for t in res_long.trades)


def test_no_lookahead_future_perturbation():
    """Changing bars after index K must not change equity/positions up to K-1."""
    rng = np.random.default_rng(11)
    c = 100 * np.exp(np.cumsum(rng.normal(0.0002, 0.011, 800)))
    o = np.r_[c[0], c[:-1]]
    hi, lo = np.maximum(o, c) * 1.004, np.minimum(o, c) * 0.996
    df = _frame(list(zip(o, hi, lo, c)))
    base = run_backtest(df, BacktestConfig(costs=COSTS))
    K = 500
    df2 = df.copy()
    shock = np.exp(rng.normal(0, 0.05, len(df) - K))
    for col in ("open", "high", "low", "close"):
        df2.loc[K:, col] = df2.loc[K:, col].to_numpy() * shock
    df2["high"] = df2[["open", "high", "low", "close"]].max(axis=1)
    df2["low"] = df2[["open", "high", "low", "close"]].min(axis=1)
    pert = run_backtest(df2, BacktestConfig(costs=COSTS))
    np.testing.assert_allclose(base.equity[:K], pert.equity[:K])
    np.testing.assert_array_equal(base.position[:K], pert.position[:K])


def test_costs_reduce_pnl_monotonically():
    rng = np.random.default_rng(3)
    c = 100 * np.exp(np.cumsum(rng.normal(0.0004, 0.01, 1200)))
    o = np.r_[c[0], c[:-1]]
    df = _frame(list(zip(o, np.maximum(o, c) * 1.003, np.minimum(o, c) * 0.997, c)))
    eq = []
    for ticks in (0.0, 0.25, 1.0):
        r = run_backtest(df, BacktestConfig(sizing=FIXED1, costs=CostModel(slippage_ticks_per_side=ticks)))
        eq.append(r.equity[-1])
    assert eq[0] > eq[1] > eq[2]


def test_vol_target_sizing_floors_and_clamps():
    s = SizingConfig(target_annual_vol=0.125, max_contracts=2, min_contracts=1)
    # capital 100k, price 4000, sigma 1%/day -> n = 12500 / (200000*0.1587) = 0.39 -> clamp to 1
    assert size_contracts(s, 100_000, 4000, 0.01, 50) == 1
    # sigma 0.2%/day -> n = 12500/(200000*0.0317)=1.97 -> floor 1 (never exceed target)
    assert size_contracts(s, 100_000, 4000, 0.002, 50) == 1
    assert size_contracts(s, 1_000_000, 4000, 0.002, 50) == 2
    assert size_contracts(SizingConfig(min_contracts=0), 1_000, 4000, 0.01, 50) == 0


def test_window_restricts_trading_but_uses_warmup():
    rng = np.random.default_rng(5)
    c = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.012, 1000)))
    o = np.r_[c[0], c[:-1]]
    df = _frame(list(zip(o, np.maximum(o, c) * 1.004, np.minimum(o, c) * 0.996, c)))
    start = df["timestamp"].iloc[600].strftime("%Y-%m-%d")
    res = run_backtest(df, BacktestConfig(start=start, costs=COSTS))
    assert res.dates[0] == start
    assert res.diagnostics["warmup_bars_before_start"] == 600
    assert all(t.signal_date >= start for t in res.trades)
