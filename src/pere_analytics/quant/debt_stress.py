"""Debt Maturity Wall & Refinancing Cliff stress-testing engine (Pillar 1: Model 1.1).

Computes maximum supportable refinancing proceeds under simultaneous interest-rate,
NOI, and cap-rate shocks across the three institutional lender constraints:
  1. Minimum Debt Service Coverage Ratio (DSCR)
  2. Minimum Debt Yield (NOI / Loan Balance)
  3. Maximum Loan-to-Value (LTV)
"""

from __future__ import annotations

from dataclasses import dataclass

from pere_analytics.schemas.contracts import DebtTranche, RiskTier


@dataclass(frozen=True)
class RefiStressAssumptions:
    """Macro and lender underwriting assumptions at refinancing date."""

    refi_all_in_rate: float  # e.g., 0.0625 for 6.25%
    noi_shock_pct: float = 0.0  # e.g., -0.08 for -8% NOI stress
    exit_cap_rate: float = 0.060  # e.g., 6.00% valuation cap rate
    lender_min_dscr: float = 1.25
    lender_min_debt_yield: float = 0.085
    lender_max_ltv: float = 0.65
    refi_amortization_years: int | None = 30  # None for Interest-Only


@dataclass(frozen=True)
class RefiStressResult:
    """Structured refinancing risk output ready for Gold tables and IC simulators."""

    loan_id: str
    property_master_id: str
    existing_balance: float
    stressed_noi: float
    stressed_value: float
    max_proceeds_dscr: float
    max_proceeds_debt_yield: float
    max_proceeds_ltv: float
    supportable_refi_proceeds: float
    equity_cure_required: float
    stressed_dscr_at_existing: float
    stressed_debt_yield_at_existing: float
    stressed_ltv_at_existing: float
    binding_constraint: str
    risk_tier: RiskTier


def annual_debt_constant(annual_rate: float, amort_years: int | None) -> float:
    """Compute annual mortgage constant (annual debt service per $1 of loan)."""
    if annual_rate <= 0:
        raise ValueError("annual_rate must be positive.")
    if amort_years is None:
        return annual_rate
    if amort_years <= 0:
        raise ValueError("amort_years must be positive when provided.")
    monthly_rate = annual_rate / 12.0
    n_months = amort_years * 12
    monthly_pmt = (monthly_rate * (1.0 + monthly_rate) ** n_months) / (
        (1.0 + monthly_rate) ** n_months - 1.0
    )
    return monthly_pmt * 12.0


def evaluate_refi_cliff(
    loan: DebtTranche,
    baseline_annual_noi: float,
    assumptions: RefiStressAssumptions,
) -> RefiStressResult:
    """Evaluate refinancing proceeds gap and required equity cure for a single loan."""
    if baseline_annual_noi <= 0:
        raise ValueError("baseline_annual_noi must be positive.")
    if assumptions.exit_cap_rate <= 0:
        raise ValueError("exit_cap_rate must be positive.")

    stressed_noi = max(0.0, baseline_annual_noi * (1.0 + assumptions.noi_shock_pct))
    stressed_value = stressed_noi / assumptions.exit_cap_rate
    debt_const = annual_debt_constant(
        assumptions.refi_all_in_rate, assumptions.refi_amortization_years
    )

    max_dscr = (
        stressed_noi / (assumptions.lender_min_dscr * debt_const)
        if stressed_noi > 0
        else 0.0
    )
    max_dy = (
        stressed_noi / assumptions.lender_min_debt_yield if stressed_noi > 0 else 0.0
    )
    max_ltv = stressed_value * assumptions.lender_max_ltv

    constraints = {
        "DSCR": max_dscr,
        "Debt Yield": max_dy,
        "LTV": max_ltv,
    }
    binding_constraint = min(constraints, key=lambda k: constraints[k])
    supportable = constraints[binding_constraint]
    equity_cure = max(0.0, loan.principal_balance - supportable)

    annual_ds_existing = loan.principal_balance * debt_const
    stressed_dscr = stressed_noi / annual_ds_existing if annual_ds_existing > 0 else 0.0
    stressed_dy = stressed_noi / loan.principal_balance
    stressed_ltv = (
        loan.principal_balance / stressed_value if stressed_value > 0 else float("inf")
    )

    cure_ratio = equity_cure / loan.principal_balance
    if cure_ratio >= 0.10 or stressed_dscr < 1.05:
        tier = RiskTier.RED
    elif cure_ratio > 0.0 or stressed_dscr < assumptions.lender_min_dscr:
        tier = RiskTier.AMBER
    else:
        tier = RiskTier.GREEN

    return RefiStressResult(
        loan_id=loan.loan_id,
        property_master_id=loan.property_master_id,
        existing_balance=loan.principal_balance,
        stressed_noi=stressed_noi,
        stressed_value=stressed_value,
        max_proceeds_dscr=max_dscr,
        max_proceeds_debt_yield=max_dy,
        max_proceeds_ltv=max_ltv,
        supportable_refi_proceeds=supportable,
        equity_cure_required=equity_cure,
        stressed_dscr_at_existing=stressed_dscr,
        stressed_debt_yield_at_existing=stressed_dy,
        stressed_ltv_at_existing=stressed_ltv,
        binding_constraint=binding_constraint,
        risk_tier=tier,
    )
