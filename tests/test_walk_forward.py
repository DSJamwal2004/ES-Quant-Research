"""Temporal-leakage tests for the walk-forward meta-labeling filter."""

import numpy as np
import pandas as pd

from src.backtesting.portfolio import StrategyConfig
from src.models.walk_forward import MetaFilterConfig, WalkForwardMetaFilter


def _random_ohlc(n=1600, seed=1):
    rng = np.random.default_rng(seed)
    c = 1000 * np.exp(np.cumsum(rng.normal(0.0003, 0.012, n)))
    o = np.r_[c[0], c[:-1]] * (1 + rng.normal(0, 0.002, n))
    hi = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.004, n)))
    lo = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.004, n)))
    ts = pd.bdate_range("2005-01-03", periods=n, tz="America/New_York")
    return pd.DataFrame({"timestamp": ts, "open": o, "high": hi, "low": lo, "close": c,
                         "volume": rng.integers(1e5, 2e5, n)})


CFG = MetaFilterConfig(enabled=True, retrain_every=126, min_train_events=20)


def test_training_events_resolved_before_refit():
    f = WalkForwardMetaFilter(_random_ohlc(), StrategyConfig(), CFG)
    fitted = [r for r in f.refits if r["fitted"]]
    assert fitted, "expected at least one fitted refit"
    for r in fitted:
        assert r["max_train_event_end_index"] < r["refit_index"]


def test_scores_invariant_to_future_data():
    df = _random_ohlc()
    base = WalkForwardMetaFilter(df, StrategyConfig(), CFG)
    K = 1100
    df2 = df.copy()
    rng = np.random.default_rng(99)
    shock = np.exp(rng.normal(0, 0.04, len(df) - K))
    for col in ("open", "high", "low", "close"):
        df2.loc[K:, col] = df2.loc[K:, col].to_numpy() * shock
    df2["high"] = df2[["open", "high", "low", "close"]].max(axis=1)
    df2["low"] = df2[["open", "high", "low", "close"]].min(axis=1)
    pert = WalkForwardMetaFilter(df2, StrategyConfig(), CFG)
    early = [t for t in base.prob if t < K - StrategyConfig().horizon - 1]
    assert early
    for t in early:
        # any candidate scored before K was scored by a model trained only on outcomes resolved before K
        assert abs(base.prob[t] - pert.prob[t]) < 1e-12


def test_disabled_filter_approves_everything():
    f = WalkForwardMetaFilter(_random_ohlc(400), StrategyConfig(), MetaFilterConfig(enabled=False))
    assert f.approve(100, 1) == (True, None, "filter disabled")
    assert f.diagnostics() == {"enabled": False}


def test_diagnostics_fields():
    f = WalkForwardMetaFilter(_random_ohlc(), StrategyConfig(), CFG)
    d = f.diagnostics()
    assert d["n_scored"] > 0
    assert 0.0 <= d["base_rate"] <= 1.0
    assert d["brier"] >= 0
