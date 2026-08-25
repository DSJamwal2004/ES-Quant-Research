"""
tests.test_risk_sizing
======================
Unit tests for the Protocol 2.0 integer contract volatility parity sizing module.

Verifies:
  - Dimensional position sizing formula.
  - Continuous and integer contract calculation.
  - Position cap constraints (min 1, max 2 contracts).
  - Friction calculation accuracy for Base and Conservative tiers.
"""

from __future__ import annotations

import pytest

from src.risk.sizing import (
    PositionSizingResult,
    PositionSizer,
    RiskConfig,
    calculate_position_size,
)


class TestRiskSizingEngine:
    """Test suite for position sizing and friction calculations."""

    def test_standard_position_sizing_calculation(self) -> None:
        """Verify contract calculation on $100k equity at 5000 price and 15% vol."""
        result = calculate_position_size(
            entry_price=5000.0,
            annualized_vol_20d=0.15,
            capital=100000.0,
            target_vol=0.125,
            max_contracts=2,
        )
        # 1 contract nominal = $250k
        assert result.contract_nominal_usd == 250000.0
        # Dollar risk per contract = $250k * 15% = $37,500
        # Target risk = $100k * 12.5% = $12,500
        # Continuous contracts = 12500 / 37500 = 0.3333
        assert result.continuous_contracts == 0.3333
        # Rounded to nearest integer bounded by [1, 2] -> 1 contract
        assert result.integer_contracts == 1
        assert result.total_position_nominal_usd == 250000.0
        assert result.leverage_ratio == 2.5
        assert result.base_friction_usd == 16.20
        assert result.conservative_friction_usd == 28.70

    def test_position_cap_enforcement(self) -> None:
        """Verify position cap at extreme low volatility."""
        # At 3% annualized vol: N_cont = 12500 / (250000 * 0.03) = 1.6667 -> 2 contracts (capped)
        result = calculate_position_size(
            entry_price=5000.0,
            annualized_vol_20d=0.03,
            capital=100000.0,
            target_vol=0.125,
            max_contracts=2,
        )
        assert result.integer_contracts == 2
        assert result.base_friction_usd == 32.40
