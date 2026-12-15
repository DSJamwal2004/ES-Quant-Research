"""Reference-value tests for src.evaluation.performance (hand-computed expectations)."""

import math

import numpy as np
import pytest

from src.evaluation import performance as pf
from src.evaluation.metrics import compute_max_drawdown, compute_profit_factor, evaluate_trading_performance
from src.backtesting.engine import compute_performance_metrics


def test_max_drawdown_counts_initial_equity():
    # A losing first period is a drawdown from the initial equity.
    assert pf.max_drawdown([100.0, 98.0, 99.0]) == pytest.approx(0.02)


def test_max_drawdown_peak_to_trough():
    assert pf.max_drawdown([100, 110, 99, 120]) == pytest.approx(1 - 99 / 110)
    assert pf.max_drawdown([100, 101, 102]) == 0.0


def test_drawdown_duration():
    assert pf.max_drawdown_duration([100, 90, 95, 100, 80, 101]) == 2


def test_sharpe_reference_value():
    r = [0.01, -0.01, 0.02, 0.0]
    # mean = 0.005, sample sd = sqrt(5e-4/3)
    expected = 0.005 / math.sqrt(5e-4 / 3) * math.sqrt(252)
    assert pf.sharpe_ratio(r) == pytest.approx(expected, rel=1e-12)
    assert pf.sharpe_ratio(r) == pytest.approx(6.14817, rel=1e-5)


def test_sharpe_with_risk_free():
    r = np.array([0.01, -0.01, 0.02, 0.0])
    rf = 0.0252  # 1bp per day
    expected = (r.mean() - 0.0001) / r.std(ddof=1) * math.sqrt(252)
    assert pf.sharpe_ratio(r, rf_annual=rf) == pytest.approx(expected)


def test_sortino_reference_value():
    r = [0.01, -0.01, 0.02, 0.0]
    # downside deviation over all obs = sqrt(0.01^2 / 4) = 0.005
    assert pf.sortino_ratio(r) == pytest.approx(0.005 / 0.005 * math.sqrt(252))


def test_undefined_ratios_are_none():
    assert pf.sharpe_ratio([0.01]) is None
    assert pf.sharpe_ratio([0.01, 0.01, 0.01]) is None          # zero dispersion
    assert pf.sortino_ratio([0.01, 0.02, 0.0]) is None          # no downside
    assert pf.profit_factor([10.0, 20.0]) is None               # no losers
    assert pf.profit_factor([]) is None


def test_profit_factor_reference():
    assert pf.profit_factor([100.0, -50.0, 30.0]) == pytest.approx(2.6)


def test_cagr_reference():
    assert pf.cagr(0.21, 504) == pytest.approx(0.10)
    assert pf.cagr(-1.0, 100) is None


def test_equity_metrics_reports_reasons():
    ms = pf.equity_metrics([100.0, 101.0, 102.0, 103.0])
    assert ms.values["max_drawdown"] == 0.0
    assert ms.values["calmar"] is None
    assert "no drawdown" in ms.undefined["calmar"]
    assert ms.values["sortino"] is None
    assert ms.warnings  # short sample warning


def test_trade_metrics_empty():
    ms = pf.trade_metrics([])
    assert ms.values["n_trades"] == 0
    assert ms.values["win_rate"] is None
    assert ms.undefined["win_rate"] == "no closed trades"


def test_relative_metrics_identity():
    rng = np.random.default_rng(0)
    b = rng.normal(0, 0.01, 500)
    ms = pf.relative_metrics(2 * b, b)
    assert ms.values["beta"] == pytest.approx(2.0)
    assert ms.values["alpha_annual"] == pytest.approx(0.0, abs=1e-12)
    assert ms.values["correlation"] == pytest.approx(1.0)


def test_var_cvar():
    r = np.linspace(-0.05, 0.05, 101)
    var, cvar = pf.historical_var_cvar(r, 0.95)
    assert var == pytest.approx(0.045, abs=1e-9)
    assert cvar >= var


# ---- legacy module regressions (audit H-1..H-3) ----

def test_legacy_drawdown_bug_fixed():
    assert compute_max_drawdown([-0.02, 0.01]) == pytest.approx(0.02)


def test_legacy_profit_factor_not_sentinel():
    assert math.isnan(compute_profit_factor([0.01, 0.02]))


def test_legacy_sortino_not_fabricated():
    rep = evaluate_trading_performance([0.01, 0.02, 0.015], total_candidates=3, n_sessions=252)
    assert math.isnan(rep.sortino_ratio)
    assert rep.to_dict()["sortino_ratio"] is None


def test_legacy_engine_drawdown_and_pf():
    m = compute_performance_metrics([-0.02, 0.03], total_trades_count=2, n_sessions=252,
                                    entry_prices=[4000.0, 4000.0])
    assert m.max_drawdown > 0.019
    m2 = compute_performance_metrics([0.02, 0.03], total_trades_count=2, n_sessions=252,
                                     entry_prices=[4000.0, 4000.0])
    assert m2.to_dict()["profit_factor"] is None
