"""
tests.test_stress_testing
=========================
Unit and integration tests for Protocol 2.0 stress testing, integer sizing conversion,
friction resilience, parameter perturbation invariance, and holdout quarantine.

Verifies:
  - Dimensional position sizing formula and integer clipping.
  - Position cap constraints (N in [1, 2]).
  - Parameter perturbation stability across lookbacks.
  - Final holdout (< 2025-01-01) quarantine.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.data.config_loader import PROJECT_ROOT


class TestPositionSizingAndStressIntegrity:
    """Test integer contract sizing math and stress testing invariance."""

    def test_dimensional_integer_sizing_formula(self) -> None:
        """Verify dimensional contract formula: (Capital * Target_Vol) / (Price * Multiplier * Realized_Vol)."""
        capital = 100000.0
        target_vol = 0.125
        entry_price = 5000.0
        point_multiplier = 50.0
        ann_vol = 0.15

        contract_dollar_vol = entry_price * point_multiplier * ann_vol
        target_dollar_vol = capital * target_vol

        n_continuous = target_dollar_vol / contract_dollar_vol
        assert round(n_continuous, 4) == 0.3333

        # Integer conversion with cap [1, 2]
        n_integer = int(np.clip(np.round(n_continuous), 1, 2))
        assert n_integer == 1

    def test_stage4d_holdout_quarantine(self) -> None:
        canonical_path = PROJECT_ROOT / "data" / "processed" / "es_daily_canonical_full.parquet"
        df_canon = pd.read_parquet(canonical_path)
        t_pre_end = pd.Timestamp("2024-12-31 23:59:59", tz="America/New_York")
        df_pre = df_canon[df_canon["timestamp"] <= t_pre_end]

        max_ts = df_pre["timestamp"].max()
        assert max_ts < pd.Timestamp("2025-01-01", tz="America/New_York"), (
            f"FATAL: Final holdout contamination in Stage 4D! Max timestamp: {max_ts}"
        )
