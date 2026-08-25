"""
src.risk.sizing
===============
Authoritative Implementation of Protocol 2.0 Integer-Contract Volatility Parity Sizing Engine.

Mathematical Formulation:
-------------------------
1. Contract Annualized Dollar Volatility:
   sigma_$,contract = Entry_Price * Point_Multiplier * Realized_Vol_20d * sqrt(252)

2. Target Annualized Portfolio Dollar Volatility:
   Target_Risk_$ = Capital * Target_Annualized_Vol

3. Continuous Contract Sizing:
   N_cont = Target_Risk_$ / sigma_$,contract
          = (Capital * Target_Vol) / (Entry_Price * 50 * Realized_Vol_20d * sqrt(252))

4. Executable Integer Contract Conversion (Conservative Rounding with Position Cap):
   N_int = clip(round(N_cont), 1, Max_Contracts)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence
import numpy as np
import pandas as pd


@dataclass(frozen=True)
class RiskConfig:
    """Institutional Risk Management Configuration for CME Globex ES Futures."""
    reference_capital_usd: float = 100000.0       # $100k standard reference equity
    target_annualized_vol: float = 0.125          # 12.5% target portfolio volatility
    point_multiplier: float = 50.0                # $50 per index point for ES
    min_contracts: int = 1                        # Minimum executable contract size
    max_contracts: int = 2                        # Maximum hard contract position cap
    commission_roundturn_usd: float = 1.00        # $0.50 per side
    exchange_fees_usd: float = 2.70               # $1.35 per side
    base_slippage_ticks: float = 0.50             # 0.25 tick per side = $12.50 ($16.20 total)
    conservative_slippage_ticks: float = 1.00     # 0.50 tick per side = $25.00 ($28.70 total)
    tick_size: float = 0.25                       # 0.25 index points


@dataclass(frozen=True)
class PositionSizingResult:
    """Calculated position sizing outputs for an individual trade."""
    continuous_contracts: float
    integer_contracts: int
    contract_nominal_usd: float
    total_position_nominal_usd: float
    leverage_ratio: float
    contract_annualized_vol_pct: float
    target_portfolio_vol_pct: float
    base_friction_usd: float
    conservative_friction_usd: float


class PositionSizer:
    """Authoritative Protocol 2.0 Integer-Contract Volatility Parity Position Sizer."""

    def __init__(self, config: RiskConfig | None = None) -> None:
        self.config = config or RiskConfig()

    def calculate_size(
        self,
        entry_price: float,
        realized_vol_20d_daily: float | None = None,
        annualized_vol_20d: float | None = None,
    ) -> PositionSizingResult:
        """
        Calculate executable integer contracts for a trade entry.

        Parameters
        ----------
        entry_price : float
            Execution entry price (e.g. 5000.0).
        realized_vol_20d_daily : float, optional
            20-day daily standard deviation of log returns.
        annualized_vol_20d : float, optional
            Annualized 20-day volatility (realized_vol_20d_daily * sqrt(252)).

        Returns
        -------
        PositionSizingResult
        """
        if entry_price <= 0:
            raise ValueError(f"Entry price must be positive, got {entry_price}")

        if annualized_vol_20d is not None and annualized_vol_20d > 0:
            ann_vol = annualized_vol_20d
        elif realized_vol_20d_daily is not None and realized_vol_20d_daily > 0:
            ann_vol = realized_vol_20d_daily * np.sqrt(252.0)
        else:
            ann_vol = self.config.target_annualized_vol  # fallback to target

        # 1 Contract nominal and dollar volatility
        contract_nominal = entry_price * self.config.point_multiplier
        contract_dollar_vol = contract_nominal * ann_vol
        target_dollar_vol = self.config.reference_capital_usd * self.config.target_annualized_vol

        n_cont = target_dollar_vol / contract_dollar_vol
        n_int = int(np.clip(np.round(n_cont), self.config.min_contracts, self.config.max_contracts))

        total_nominal = n_int * contract_nominal
        leverage = total_nominal / self.config.reference_capital_usd

        # Friction costs ($16.20 base = $1.00 comm + $2.70 fees + $12.50 slippage (1 tick total); $28.70 cons = $1.00 comm + $2.70 fees + $25.00 slippage (2 ticks total))
        base_cost = n_int * (self.config.commission_roundturn_usd + self.config.exchange_fees_usd + 12.50)
        cons_cost = n_int * (self.config.commission_roundturn_usd + self.config.exchange_fees_usd + 25.00)

        return PositionSizingResult(
            continuous_contracts=round(float(n_cont), 4),
            integer_contracts=n_int,
            contract_nominal_usd=round(contract_nominal, 2),
            total_position_nominal_usd=round(total_nominal, 2),
            leverage_ratio=round(leverage, 4),
            contract_annualized_vol_pct=round(ann_vol * 100.0, 2),
            target_portfolio_vol_pct=round(self.config.target_annualized_vol * 100.0, 2),
            base_friction_usd=round(base_cost, 2),
            conservative_friction_usd=round(cons_cost, 2),
        )


def calculate_position_size(
    entry_price: float,
    realized_vol_20d_daily: float | None = None,
    annualized_vol_20d: float | None = None,
    capital: float = 100000.0,
    target_vol: float = 0.125,
    max_contracts: int = 2,
) -> PositionSizingResult:
    """Convenience function to compute position size."""
    cfg = RiskConfig(reference_capital_usd=capital, target_annualized_vol=target_vol, max_contracts=max_contracts)
    sizer = PositionSizer(config=cfg)
    return sizer.calculate_size(entry_price=entry_price, realized_vol_20d_daily=realized_vol_20d_daily, annualized_vol_20d=annualized_vol_20d)
