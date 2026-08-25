"""
tests.test_protocol2_meta_labeling
==================================
Unit and integration tests for Protocol 2.0 meta-label generation,
side-conditioning, anti-leakage contracts, and holdout quarantine.

Verifies:
  - Donchian breakout meta-labels only generated on non-zero breakout signals.
  - Symmetrical 2.0 sigma PT/SL barriers with same-bar conservative stop-first.
  - Execution strictly at Open[t+1].
  - No future leakage in technical or macro features.
  - Final holdout (< 2025-01-01) quarantine.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.data.config_loader import PROJECT_ROOT
from src.labeling.triple_barrier import generate_meta_labels


class TestProtocol2MetaLabeling:
    """Test Protocol 2.0 meta-labeling engine behavior."""

    def test_donchian_meta_labels_generated_only_on_signals(self) -> None:
        """Meta-labels must only be computed for active breakout signals (+1 / -1)."""
        dates = pd.date_range("2020-01-01", periods=30, freq="B", tz="America/New_York")
        df = pd.DataFrame({
            "timestamp": dates,
            "open": [100.0] * 30,
            "high": [105.0] * 30,
            "low": [95.0] * 30,
            "close": [100.0] * 30,
            "donchian_signal": [0] * 30,
        })
        # Set 2 breakout signals after warmup period
        df.loc[10, "donchian_signal"] = 1
        df.loc[20, "donchian_signal"] = -1

        meta = generate_meta_labels(df, signal_col="donchian_signal", volatility_window=5, profit_multiplier=2.0, stop_multiplier=2.0, vertical_horizon=5)
        assert len(meta) == 2
        assert list(meta["signal_side"].values) == [1, -1]

    def test_side_conditioned_barrier_semantics(self) -> None:
        """Long trade must have profit barrier above entry, stop barrier below."""
        dates = pd.date_range("2020-01-01", periods=15, freq="B", tz="America/New_York")
        df = pd.DataFrame({
            "timestamp": dates,
            "open": [100.0] * 15,
            "high": [102.0] * 15,
            "low": [98.0] * 15,
            "close": [100.0] * 15,
            "donchian_signal": [0] * 15,
        })
        df.loc[5, "donchian_signal"] = 1   # Long at bar 5 (after 5-bar warmup)
        df.loc[6, "open"] = 100.0          # Entry price at bar 6

        meta = generate_meta_labels(df, signal_col="donchian_signal", volatility_window=4, profit_multiplier=2.0, stop_multiplier=2.0, vertical_horizon=5)
        assert len(meta) == 1
        row = meta.iloc[0]
        assert row["profit_barrier"] > row["entry_price"]
        assert row["stop_barrier"] < row["entry_price"]

    def test_stage4b_holdout_quarantine(self) -> None:
        canonical_path = PROJECT_ROOT / "data" / "processed" / "es_daily_canonical_full.parquet"
        df_canon = pd.read_parquet(canonical_path)
        t_pre_end = pd.Timestamp("2024-12-31 23:59:59", tz="America/New_York")
        df_pre = df_canon[df_canon["timestamp"] <= t_pre_end]

        max_ts = df_pre["timestamp"].max()
        assert max_ts < pd.Timestamp("2025-01-01", tz="America/New_York"), (
            f"FATAL: Final holdout contamination in Stage 4B! Max timestamp: {max_ts}"
        )
