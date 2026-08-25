"""
tests.test_features
===================
Unit and anti-leakage tests for returns, volatility, and technical feature engines.

Verifies:
  - Exact mathematical formulas for simple and log returns.
  - Return identity: log(1 + R) == r within floating-point tolerance.
  - Lookback requirements and NaN preservation (no silent forward filling).
  - Volatility estimators (sample std, EWMA, ATR, Parkinson).
  - Anti-leakage / temporal causality: modifying future price P_{t+k} does NOT alter features at t.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.features.returns import (
    compute_simple_returns,
    compute_log_returns,
    add_return_features,
)
from src.features.volatility import (
    compute_rolling_std,
    compute_ewma_volatility,
    compute_parkinson_volatility,
    compute_atr,
    compute_true_range,
    add_volatility_features,
)
from src.features.technical import (
    compute_sma,
    compute_ema,
    compute_bollinger_bands,
    compute_rsi,
    compute_macd,
    generate_technical_features,
)


@pytest.fixture
def sample_prices() -> pd.Series:
    """Deterministic synthetic price series of length 50."""
    np.random.seed(42)
    base = 5000.0
    returns = np.random.normal(loc=0.0005, scale=0.01, size=50)
    prices = base * np.cumprod(1 + returns)
    dates = pd.date_range("2024-01-01", periods=50, freq="B", tz="America/New_York")
    return pd.Series(prices, index=dates, name="close")


@pytest.fixture
def sample_ohlcv_df(sample_prices: pd.Series) -> pd.DataFrame:
    """Deterministic OHLCV dataframe."""
    close = sample_prices
    high = close * 1.005
    low = close * 0.995
    open_ = (high + low) / 2.0
    volume = pd.Series(1_000_000, index=close.index, dtype="int64")
    return pd.DataFrame({
        "timestamp": close.index,
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
    })


class TestReturns:
    """Test return calculation mathematics and identities."""

    def test_simple_return_formula(self, sample_prices: pd.Series) -> None:
        ret = compute_simple_returns(sample_prices, periods=1)
        expected = (sample_prices.iloc[1] - sample_prices.iloc[0]) / sample_prices.iloc[0]
        assert np.isnan(ret.iloc[0])
        assert np.isclose(ret.iloc[1], expected, atol=1e-10)

    def test_log_return_formula(self, sample_prices: pd.Series) -> None:
        log_ret = compute_log_returns(sample_prices, periods=1)
        expected = np.log(sample_prices.iloc[1] / sample_prices.iloc[0])
        assert np.isnan(log_ret.iloc[0])
        assert np.isclose(log_ret.iloc[1], expected, atol=1e-10)

    def test_return_mathematical_identity(self, sample_prices: pd.Series) -> None:
        ret = compute_simple_returns(sample_prices, periods=1).dropna()
        log_ret = compute_log_returns(sample_prices, periods=1).dropna()
        # Identity: ln(1 + R) == r
        max_diff = (log_ret - np.log(1 + ret)).abs().max()
        assert max_diff < 1e-12, f"Mathematical identity violation: max diff={max_diff}"

    def test_multi_period_returns(self, sample_prices: pd.Series) -> None:
        ret_5 = compute_simple_returns(sample_prices, periods=5)
        assert ret_5.iloc[:5].isna().all()
        expected_5 = sample_prices.iloc[5] / sample_prices.iloc[0] - 1.0
        assert np.isclose(ret_5.iloc[5], expected_5, atol=1e-10)


class TestVolatilityEstimators:
    """Test volatility measures."""

    def test_rolling_std_lookback_and_values(self, sample_prices: pd.Series) -> None:
        log_ret = compute_log_returns(sample_prices, periods=1)
        vol_20 = compute_rolling_std(log_ret, window=20, annualize=False)
        assert vol_20.iloc[:20].isna().all()  # 1 NaN from diff + 19 NaNs from rolling(20)
        expected = log_ret.iloc[1:21].std()
        assert np.isclose(vol_20.iloc[20], expected, atol=1e-10)

    def test_ewma_volatility_responsiveness(self, sample_prices: pd.Series) -> None:
        log_ret = compute_log_returns(sample_prices, periods=1)
        ewma_vol = compute_ewma_volatility(log_ret, decay_lambda=0.94, annualize=True)
        assert len(ewma_vol) == len(sample_prices)
        assert (ewma_vol.dropna() > 0).all()

    def test_atr_and_true_range(self, sample_ohlcv_df: pd.DataFrame) -> None:
        tr = compute_true_range(sample_ohlcv_df["high"], sample_ohlcv_df["low"], sample_ohlcv_df["close"])
        assert (tr >= 0).all()
        atr = compute_atr(sample_ohlcv_df["high"], sample_ohlcv_df["low"], sample_ohlcv_df["close"], window=14)
        assert (atr.dropna() > 0).all()


class TestTechnicalIndicators:
    """Test technical indicators and lookbacks."""

    def test_sma_lookback_nans(self, sample_prices: pd.Series) -> None:
        sma_20 = compute_sma(sample_prices, window=20)
        assert sma_20.iloc[:19].isna().all()
        assert not np.isnan(sma_20.iloc[19])
        assert np.isclose(sma_20.iloc[19], sample_prices.iloc[:20].mean(), atol=1e-10)

    def test_bollinger_bands_geometry(self, sample_prices: pd.Series) -> None:
        bb = compute_bollinger_bands(sample_prices, window=20, num_std=2.0)
        valid = bb.dropna()
        assert (valid["bb_upper"] >= valid["bb_middle"]).all()
        assert (valid["bb_middle"] >= valid["bb_lower"]).all()
        assert (valid["bb_bandwidth"] >= 0).all()

    def test_rsi_bounds(self, sample_prices: pd.Series) -> None:
        rsi = compute_rsi(sample_prices, window=14)
        valid_rsi = rsi.dropna()
        assert (valid_rsi >= 0.0).all() and (valid_rsi <= 100.0).all()


class TestAntiLeakageCausality:
    """Test that modifying future data does NOT alter past or current features."""

    def test_no_future_leakage_in_features(self, sample_ohlcv_df: pd.DataFrame) -> None:
        # 1. Compute baseline features
        feat_orig = generate_technical_features(sample_ohlcv_df)

        # 2. Modify future rows (e.g. index 30 onwards)
        df_perturbed = sample_ohlcv_df.copy()
        df_perturbed.loc[df_perturbed.index[30:], "close"] = df_perturbed.loc[df_perturbed.index[30:], "close"] * 2.0
        df_perturbed.loc[df_perturbed.index[30:], "high"] = df_perturbed.loc[df_perturbed.index[30:], "high"] * 2.0
        df_perturbed.loc[df_perturbed.index[30:], "low"] = df_perturbed.loc[df_perturbed.index[30:], "low"] * 2.0

        feat_perturbed = generate_technical_features(df_perturbed)

        # 3. Verify that rows 0 to 29 are EXACTLY identical
        numeric_cols = feat_orig.select_dtypes(include="number").columns
        diff = (feat_orig[numeric_cols].iloc[:30] - feat_perturbed[numeric_cols].iloc[:30]).abs().max().max()
        assert diff == 0.0 or np.isnan(diff), f"Future perturbation leaked into past features! Diff: {diff}"

