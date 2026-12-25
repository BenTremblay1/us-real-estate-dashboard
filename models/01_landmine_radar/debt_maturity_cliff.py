"""Model 1.1 — Debt Maturity Wall & Refinancing Cliff Radar (Pillar 1: Landmine Radar).

Replaces static single-point DSCR spreadsheets with a joint-path Monte Carlo
Cash-Flow-at-Risk (CFaR) simulation across correlated SOFR rates, sector NOI shocks,
and exit cap-rate expansion, evaluating lender DSCR, Debt Yield, and LTV binding
constraints for every maturing loan across the portfolio.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from pere_analytics.quant.debt_stress import annual_debt_constant
from pere_analytics.schemas.contracts import (
    GoldPredictionSignal,
    ModelBacktestMetric,
    ModelPillar,
    RiskTier,
)

# Correlated macro/CRE shock covariance structure: [rate_bps_chg, noi_pct_chg, cap_bps_chg]
# Higher rates correlate positively with cap expansion (+0.72) and negatively with NOI (-0.35).
SHOCK_CORR = np.array(
    [
        [1.00, -0.35, 0.72],
        [-0.35, 1.00, -0.58],
        [0.72, -0.58, 1.00],
    ],
    dtype=float,
)


def run_debt_maturity_cliff(
    staged_dir: Path | str = "data/02_staged/synthetic",
    run_id: str = "run_latest",
    as_of: date | None = None,
    n_sims: int = 1000,
    seed: int = 42,
) -> dict[str, Any]:
    """Run Monte Carlo refinancing cliff stress across all portfolio debt tranches."""
    base = Path(staged_dir)
    props = pd.read_parquet(base / "properties.parquet")
    fins = pd.read_parquet(base / "financials.parquet")
    loans = pd.read_parquet(base / "debt_tranches.parquet")
    argus = pd.read_parquet(base / "argus_valuations.parquet")

    latest_dt = pd.to_datetime(fins["period_end_date"]).max().date()
    as_of_date = as_of or latest_dt

    # Trailing 4-quarter annualized NOI per property
    fins_sorted = fins.sort_values(["property_master_id", "period_end_date"])
    t12_noi = (
        fins_sorted.groupby("property_master_id").tail(4)
        .groupby("property_master_id")["noi_actual"]
        .sum()
        .rename("t12_noi")
    )
    latest_cap = (
        argus.sort_values(["property_master_id", "period_end_date"])
        .groupby("property_master_id")
        .tail(1)
        .set_index("property_master_id")["exit_cap_rate"]
    )

    df = (
        loans.merge(
            props[["property_master_id", "property_name", "sector", "metro_name", "gav_usd"]],
            on="property_master_id",
            how="left",
        )
        .merge(t12_noi, on="property_master_id", how="left")
        .merge(latest_cap, on="property_master_id", how="left")
    )

    rng = np.random.default_rng(seed)
    chol = np.linalg.cholesky(SHOCK_CORR)

    # Sector-specific NOI and cap rate volatilities & drifts
    sector_vol = {
        "office": (0.095, 75.0, -0.055, 55.0),
        "retail": (0.055, 45.0, 0.005, 15.0),
        "multifamily": (0.048, 40.0, 0.012, 10.0),
        "industrial": (0.045, 38.0, 0.022, 5.0),
        "self_storage": (0.042, 35.0, 0.025, 0.0),
        "senior_living_il": (0.062, 48.0, 0.020, 10.0),
        "senior_living_al_mc": (0.072, 55.0, 0.015, 15.0),
        "skilled_nursing": (0.080, 60.0, -0.005, 25.0),
        "medical_office": (0.040, 35.0, 0.015, 5.0),
    }

    baseline_sofr = 0.0395
    detail_rows: list[dict[str, Any]] = []
    signals: list[GoldPredictionSignal] = []

    for row in df.itertuples(index=False):
        noi_sd, cap_sd_bps, noi_drift, cap_drift_bps = sector_vol.get(
            str(row.sector), (0.055, 45.0, 0.0, 15.0)
        )
        mat_dt = pd.to_datetime(row.maturity_date).date()
        months_to_mat = max(1, (mat_dt - as_of_date).days // 30)
        horizon_q = max(1, round(months_to_mat / 3.0))
        horizon_scale = np.sqrt(min(horizon_q, 12) / 4.0)

        z = rng.standard_normal((n_sims, 3)) @ chol.T
        rate_shocks = 0.0095 * horizon_scale * z[:, 0]
        noi_shocks = noi_drift * (horizon_q / 4.0) + noi_sd * horizon_scale * z[:, 1]
        cap_shocks = (cap_drift_bps + cap_sd_bps * horizon_scale * z[:, 2]) / 10_000.0

        # Refinancing all-in rate at maturity
        spread_dec = (
            float(row.coupon_or_spread_bps) / 10_000.0
            if bool(row.is_floating)
            else max(0.019, float(row.coupon_or_spread_bps) / 10_000.0 - 0.036)
        )
        refi_rates = np.clip(baseline_sofr + spread_dec + rate_shocks, 0.040, 0.115)
        noi_paths = np.maximum(float(row.t12_noi) * (1.0 + noi_shocks), 1.0)
        cap_paths = np.clip(float(row.exit_cap_rate) + cap_shocks, 0.040, 0.135)
        val_paths = noi_paths / cap_paths

        amort = None if pd.isna(row.amortization_years) else int(row.amortization_years)
        dc_paths = np.array([annual_debt_constant(float(r), amort) for r in refi_rates])

        max_dscr = noi_paths / (float(row.covenant_min_dscr) * dc_paths)
        max_dy = noi_paths / float(row.covenant_min_debt_yield)
        max_ltv = val_paths * float(row.covenant_max_ltv)

        stacked = np.vstack([max_dscr, max_dy, max_ltv])
        binding_idx = np.argmin(stacked, axis=0)
        supportable = np.min(stacked, axis=0)
        cures = np.maximum(0.0, float(row.principal_balance) - supportable)

        dscr_paths = noi_paths / (float(row.principal_balance) * dc_paths)
        dy_paths = noi_paths / float(row.principal_balance)
        ltv_paths = float(row.principal_balance) / val_paths

        p_cash_in = float(np.mean(cures > 0.0))
        cure_mean = float(np.mean(cures))
        cure_p10 = float(np.percentile(cures, 10))
        cure_p50 = float(np.percentile(cures, 50))
        cure_p90 = float(np.percentile(cures, 90))
        dscr_p50 = float(np.percentile(dscr_paths, 50))
        dy_p50 = float(np.percentile(dy_paths, 50))
        ltv_p50 = float(np.percentile(ltv_paths, 50))

        constraint_names = ["DSCR", "Debt Yield", "LTV"]
        counts = np.bincount(binding_idx, minlength=3)
        binding_name = constraint_names[int(np.argmax(counts))]

        cure_ratio = cure_p50 / float(row.principal_balance)
        cap_expiring_soon = (
            bool(row.is_floating)
            and pd.notna(row.sofr_cap_expiry_date)
            and (pd.to_datetime(row.sofr_cap_expiry_date).date() - as_of_date).days <= 365
        )

        if p_cash_in >= 0.60 or cure_ratio >= 0.08 or dscr_p50 < 1.10:
            tier = RiskTier.RED
            action = (
                "Initiate lender extension/modification 12-18M early, reserve equity cure, "
                "or evaluate strategic disposition before maturity cliff"
            )
        elif p_cash_in >= 0.25 or dscr_p50 < 1.25 or cap_expiring_soon:
            tier = RiskTier.AMBER
            action = (
                "Price replacement SOFR rate cap / swap early and review partial paydown vs. "
                "refinance sizing options"
            )
        else:
            tier = RiskTier.GREEN
            action = "Monitor quarterly; refinancing proceeds comfortably exceed balance"

        cap_note = " | SOFR cap expires <12M" if cap_expiring_soon else ""
        driver = (
            f"Binding: {binding_name} | P(Cash-In)={p_cash_in*100:.0f}% | "
            f"P50 DSCR={dscr_p50:.2f}x, DY={dy_p50*100:.1f}%, LTV={ltv_p50*100:.0f}%{cap_note}"
        )

        detail_rows.append(
            {
                "loan_id": row.loan_id,
                "property_master_id": row.property_master_id,
                "property_name": row.property_name,
                "fund_id": row.fund_id,
                "sector": row.sector,
                "metro_name": row.metro_name,
                "lender_name": row.lender_name,
                "maturity_year": mat_dt.year,
                "maturity_date": mat_dt.isoformat(),
                "is_floating": bool(row.is_floating),
                "cap_expiring_12m": cap_expiring_soon,
                "principal_balance_usd": float(row.principal_balance),
                "t12_noi_usd": float(row.t12_noi),
                "p_cash_in_refi": round(p_cash_in, 4),
                "expected_equity_cure_usd": round(cure_mean, 0),
                "p50_equity_cure_usd": round(cure_p50, 0),
                "p90_equity_cure_usd": round(cure_p90, 0),
                "stressed_dscr_p50": round(dscr_p50, 2),
                "stressed_dy_p50": round(dy_p50, 4),
                "stressed_ltv_p50": round(ltv_p50, 4),
                "binding_constraint": binding_name,
                "risk_tier": tier.value,
            }
        )

        signals.append(
            GoldPredictionSignal(
                run_id=run_id,
                model_id="1.1_debt_maturity_cliff",
                pillar=ModelPillar.LANDMINE_RADAR,
                entity_type="loan",
                entity_id=str(row.loan_id),
                entity_name=str(row.property_name),
                fund_id=str(row.fund_id),
                sector=str(row.sector),
                as_of_date=as_of_date,
                horizon_quarters=horizon_q,
                metric_name="expected_equity_cure_usd",
                point_estimate=round(cure_mean, 2),
                lower_bound_p10=round(cure_p10, 2),
                upper_bound_p90=round(cure_p90, 2),
                benchmark_value=0.0,
                alpha_or_gap=round(-cure_mean, 2),
                risk_tier=tier,
                primary_driver=driver,
                recommended_action=action,
                estimated_dollar_impact=round(cure_mean, 2),
            )
        )

    detail_df = pd.DataFrame(detail_rows).sort_values("expected_equity_cure_usd", ascending=False)

    # Compare Monte Carlo CFaR capture against naive static DSCR (<1.20x at current coupon)
    static_flagged = int(
        (detail_df["t12_noi_usd"] / (detail_df["principal_balance_usd"] * 0.058) < 1.20).sum()
    )
    mc_flagged = int((detail_df["risk_tier"].isin(["red", "amber"])).sum())
    total_exp_cure_b = detail_df["expected_equity_cure_usd"].sum() / 1e9
    total_p90_cure_b = detail_df["p90_equity_cure_usd"].sum() / 1e9

    backtest = ModelBacktestMetric(
        run_id=run_id,
        model_id="1.1_debt_maturity_cliff",
        pillar=ModelPillar.LANDMINE_RADAR,
        validation_method="Joint Cholesky Monte Carlo CFaR (1,000 correlated paths)",
        n_folds=1,
        embargo_periods=0,
        primary_metric_name="early_cliff_loans_captured",
        primary_metric_value=float(mc_flagged),
        baseline_metric_value=float(static_flagged),
        economic_lift_summary=(
            f"Flags {mc_flagged} Red/Amber loans vs {static_flagged} under static DSCR; "
            f"Expected Portfolio Equity Cure=${total_exp_cure_b:.2f}B (P90 Tail=${total_p90_cure_b:.2f}B)"
        ),
    )

    return {
        "signals": signals,
        "detail_df": detail_df,
        "backtest": backtest,
        "summary": {
            "total_debt_usd": float(detail_df["principal_balance_usd"].sum()),
            "red_loan_count": int((detail_df["risk_tier"] == "red").sum()),
            "amber_loan_count": int((detail_df["risk_tier"] == "amber").sum()),
            "expected_equity_cure_usd": float(detail_df["expected_equity_cure_usd"].sum()),
            "p90_equity_cure_usd": float(detail_df["p90_equity_cure_usd"].sum()),
        },
    }
