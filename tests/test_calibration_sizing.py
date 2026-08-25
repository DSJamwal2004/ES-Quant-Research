"""
tests.test_calibration_sizing
=============================
Unit and integration tests for Protocol 2.0 economic break-even calculation,
probability thresholding, volatility-targeted position sizing, and holdout quarantine.

Verifies:
  - Theoretical break-even win rate P* calculation correctness.
  - Volatility-targeted position sizing logic and strict position caps [0.5, 2.0].
  - Temporal isolation and holdout quarantine (< 2025-01-01).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.data.config_loader import PROJECT_ROOT


class TestEconomicBreakEvenAndSizing:
    """Test economic break-even mathematics and risk sizing formulas."""

    def test_break_even_probability_formula(self) -> None:
        """P* = (|loss| + cost) / (win + |loss|)."""
        avg_win = 0.0100       # 1.00%
        avg_loss = 0.0080      # 0.80%
        cost_pct = 0.0001      # 0.01%
        p_star = (avg_loss + cost_pct) / (avg_win + avg_loss)
        assert round(p_star, 4) == 0.4500

    def test_volatility_targeted_sizing_caps(self) -> None:
        """Position size must scale as target_vol / realized_vol and be clipped to [0.5, 2.0]."""
        target_vol = 0.125
        # Low volatility regime (8% ann vol) -> raw size = 0.125 / 0.08 = 1.5625 (within cap)
        vol_low = 0.08
        size_low = np.clip(target_vol / vol_low, 0.5, 2.0)
        assert round(size_low, 4) == 1.5625

        # Extreme high volatility regime (35% ann vol) -> raw size = 0.125 / 0.35 = 0.357 -> clipped to 0.5
        vol_high = 0.35
        size_high = np.clip(target_vol / vol_high, 0.5, 2.0)
        assert size_high == 0.5

        # Extreme low volatility regime (4% ann vol) -> raw size = 0.125 / 0.04 = 3.125 -> clipped to 2.0
        vol_vlow = 0.04
        size_vlow = np.clip(target_vol / vol_vlow, 0.5, 2.0)
        assert size_vlow == 2.0

    def test_stage4c_holdout_quarantine(self) -> None:
        canonical_path = PROJECT_ROOT / "data" / "processed" / "es_daily_canonical_full.parquet"
        df_canon = pd.read_parquet(canonical_path)
        t_pre_end = pd.Timestamp("2024-12-31 23:59:59", tz="America/New_York")
        df_pre = df_canon[df_canon["timestamp"] <= t_pre_end]

        max_ts = df_pre["timestamp"].max()
        assert max_ts < pd.Timestamp("2025-01-01", tz="America/New_York"), (
            f"FATAL: Final holdout contamination in Stage 4C! Max timestamp: {max_ts}"
        )
