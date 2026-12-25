"""Automated verification suite for PERE data contracts and quant primitives."""

from __future__ import annotations

import unittest
from datetime import date

from pydantic import ValidationError

from pere_analytics.quant.debt_stress import RefiStressAssumptions, evaluate_refi_cliff
from pere_analytics.quant.desmoothing import estimate_smoothing_alpha, geltner_desmooth
from pere_analytics.quant.validation import walk_forward_splits
from pere_analytics.schemas.contracts import (
    DebtTranche,
    FinancialPeriod,
    GoldPredictionSignal,
    ModelPillar,
    RiskTier,
)


class TestPointInTimeContracts(unittest.TestCase):
    def test_rejects_lookahead_available_date(self) -> None:
        with self.assertRaises(ValidationError):
            FinancialPeriod(
                property_master_id="PROP-001",
                period_end_date=date(2026, 3, 31),
                available_date=date(2026, 3, 15),  # invalid: before period end
                gross_potential_revenue=2_500_000,
                concessions_and_vacancy=150_000,
                effective_gross_income=2_350_000,
                noi_actual=1_450_000,
            )

    def test_valid_gold_signal_serialization(self) -> None:
        sig = GoldPredictionSignal(
            run_id="run_2026q4_001",
            model_id="1.1_debt_maturity_cliff",
            pillar=ModelPillar.LANDMINE_RADAR,
            entity_type="loan",
            entity_id="LOAN-8842",
            as_of_date=date(2026, 12, 23),
            horizon_quarters=4,
            metric_name="equity_cure_required_usd",
            point_estimate=12_400_000.0,
            lower_bound_p10=4_100_000.0,
            upper_bound_p90=21_800_000.0,
            risk_tier=RiskTier.RED,
            primary_driver="SOFR cap expires Q3; Debt Yield drops to 7.3% vs 8.5% hurdle",
            recommended_action="Initiate lender extension & rate-cap hedge review 12M early",
            estimated_dollar_impact=12_400_000.0,
        )
        self.assertEqual(sig.risk_tier, RiskTier.RED)
        self.assertIn("equity_cure_required_usd", sig.model_dump_json())


class TestGeltnerDesmoothing(unittest.TestCase):
    def test_exact_recovery_of_ar1_smoothed_returns(self) -> None:
        true_alpha = 0.65
        true_returns = [
            0.030, -0.015, 0.045, 0.010, -0.055, -0.030,
            0.025, 0.060, 0.012, -0.020, 0.035, 0.018,
        ]
        reported = [true_returns[0]]
        for t in range(1, len(true_returns)):
            reported.append((1.0 - true_alpha) * true_returns[t] + true_alpha * reported[t - 1])

        res = geltner_desmooth(reported, alpha=true_alpha)
        for recovered, actual in zip(res.desmoothed_returns, true_returns[1:]):
            self.assertAlmostEqual(recovered, actual, places=10)
        self.assertGreater(res.volatility_multiplier, 1.5)

    def test_estimated_alpha_detects_positive_smoothing(self) -> None:
        # Smooth upward/downward cycle typical of NCREIF quarterly appraisals
        smoothed = [0.02, 0.022, 0.024, 0.021, 0.015, 0.006, -0.004, -0.012, -0.015, -0.010, -0.002, 0.008]
        alpha_hat = estimate_smoothing_alpha(smoothed)
        self.assertGreater(alpha_hat, 0.5)


class TestDebtRefiCliff(unittest.TestCase):
    def test_identifies_red_refi_cliff_and_binding_constraint(self) -> None:
        loan = DebtTranche(
            loan_id="LOAN-OFFICE-01",
            property_master_id="PROP-CHI-101",
            fund_id="FUND-CORE-PLUS-III",
            lender_name="MoneyCenter Bank",
            principal_balance=100_000_000.0,
            is_floating=True,
            coupon_or_spread_bps=245.0,
            sofr_cap_strike_bps=350.0,
            sofr_cap_expiry_date=date(2027, 6, 30),
            maturity_date=date(2027, 9, 30),
        )
        # Baseline NOI $8.2M, -10% NOI shock -> $7.38M NOI; 6.50% refi rate (30yr amort ~7.58% const)
        assumptions = RefiStressAssumptions(
            refi_all_in_rate=0.065,
            noi_shock_pct=-0.10,
            exit_cap_rate=0.0725,
            lender_min_dscr=1.25,
            lender_min_debt_yield=0.085,
            lender_max_ltv=0.65,
            refi_amortization_years=30,
        )
        res = evaluate_refi_cliff(loan, baseline_annual_noi=8_200_000.0, assumptions=assumptions)
        self.assertEqual(res.risk_tier, RiskTier.RED)
        self.assertEqual(res.binding_constraint, "LTV")
        self.assertGreater(res.equity_cure_required, 30_000_000.0)
        self.assertAlmostEqual(res.stressed_noi, 7_380_000.0, places=2)

    def test_healthy_self_storage_loan_is_green(self) -> None:
        loan = DebtTranche(
            loan_id="LOAN-SS-12",
            property_master_id="PROP-SS-DAL-04",
            fund_id="FUND-ALT-STORAGE-II",
            lender_name="LifeCo Debt",
            principal_balance=25_000_000.0,
            is_floating=False,
            coupon_or_spread_bps=525.0,
            maturity_date=date(2028, 3, 31),
        )
        assumptions = RefiStressAssumptions(
            refi_all_in_rate=0.0575,
            noi_shock_pct=0.02,
            exit_cap_rate=0.0575,
            lender_min_dscr=1.25,
            lender_min_debt_yield=0.085,
            lender_max_ltv=0.65,
            refi_amortization_years=None,  # IO
        )
        res = evaluate_refi_cliff(loan, baseline_annual_noi=2_700_000.0, assumptions=assumptions)
        self.assertEqual(res.risk_tier, RiskTier.GREEN)
        self.assertEqual(res.equity_cure_required, 0.0)


class TestWalkForwardValidation(unittest.TestCase):
    def test_zero_overlap_and_strict_temporal_ordering_with_embargo(self) -> None:
        quarters = [f"{y}Q{q}" for y in range(2016, 2026) for q in range(1, 5)]
        splits = walk_forward_splits(
            ordered_periods=quarters,
            min_train_periods=16,
            test_window=4,
            embargo_periods=3,  # e.g., 4Q forward target requires 3Q embargo gap
        )
        self.assertGreaterEqual(len(splits), 4)
        for sp in splits:
            train_set = set(sp.train_periods)
            embargo_set = set(sp.embargo_periods)
            test_set = set(sp.test_periods)
            self.assertTrue(train_set.isdisjoint(embargo_set))
            self.assertTrue(train_set.isdisjoint(test_set))
            self.assertTrue(embargo_set.isdisjoint(test_set))
            self.assertEqual(len(sp.embargo_periods), 3)
            self.assertEqual(len(sp.test_periods), 4)
            # Every test period strictly follows train and embargo
            self.assertLess(max(sp.train_periods), min(sp.test_periods))


if __name__ == "__main__":
    unittest.main()
