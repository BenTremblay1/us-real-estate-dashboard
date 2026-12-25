"""Model 1.6 — External CMBS Distressed Acquisition Sourcing Radar (Pillar 1 + 2 Fusion).

Turns our Debt Refinancing Cliff math outward onto external market CMBS maturity walls
(Moody's Analytics CRE / Trepp surveillance feeds) fused with Pillar 2 Submarket Forward
Rent Forecasts (Model 2.1) to isolate the ultimate institutional PE acquisition thesis:

    **Good Real Estate (Strong Forward Submarket Rent) + Broken Capital Stack (Forced Refi Gap)**

Cleanly separates High-Conviction Rescue Capital / Discounted Note targets from Value Traps.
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

SECTOR_EXIT_CAPS: dict[str, float] = {
    "multifamily": 0.0545,
    "industrial": 0.0535,
    "office": 0.0785,
    "retail": 0.0640,
    "self_storage": 0.0565,
    "senior_living_il": 0.0630,
    "senior_living_al_mc": 0.0695,
    "skilled_nursing": 0.0850,
    "medical_office": 0.0615,
}


def run_cmbs_distressed_sourcing(
    staged_dir: Path | str = "data/02_staged/synthetic",
    submarket_forecast_df: pd.DataFrame | None = None,
    run_id: str = "run_latest",
    refi_rate: float = 0.0645,
    lender_min_dscr: float = 1.25,
    lender_min_dy: float = 0.085,
    lender_max_ltv: float = 0.65,
) -> dict[str, Any]:
    """Screen external CMBS maturities for High-Conviction Rescue Capital vs. Value Traps."""
    base = Path(staged_dir)
    cmbs_path = base / "external_cmbs_maturities.parquet"
    if not cmbs_path.exists():
        raise FileNotFoundError(f"Missing external CMBS table: {cmbs_path}")
    cmbs = pd.read_parquet(cmbs_path)

    # Merge forward submarket rent forecast from Model 2.1 when provided, else derive from staged submarkets
    if submarket_forecast_df is not None and len(submarket_forecast_df):
        sm_alpha = submarket_forecast_df[
            ["submarket_id", "pred_fwd_4q_rent_yoy", "supply_clock_phase", "under_construction_pct"]
        ].drop_duplicates("submarket_id")
    else:
        sm_raw = pd.read_parquet(base / "vendor_submarkets.parquet")
        sm_raw["period_end_date"] = pd.to_datetime(sm_raw["period_end_date"]).dt.date
        latest_sm = sm_raw[sm_raw["period_end_date"] == sm_raw["period_end_date"].max()].copy()
        sm_alpha = latest_sm[["submarket_id", "effective_rent_growth_yoy", "under_construction_pct"]].rename(
            columns={"effective_rent_growth_yoy": "pred_fwd_4q_rent_yoy"}
        )
        sm_alpha["supply_clock_phase"] = "Balanced Growth"

    df = cmbs.merge(sm_alpha, on="submarket_id", how="left")
    df["pred_fwd_4q_rent_yoy"] = df["pred_fwd_4q_rent_yoy"].fillna(0.020)
    df["supply_clock_phase"] = df["supply_clock_phase"].fillna("Balanced Growth")

    as_of = date(2026, 12, 31)
    dc = annual_debt_constant(refi_rate, amort_years=30)

    rows: list[dict[str, Any]] = []
    signals: list[GoldPredictionSignal] = []

    for row in df.itertuples(index=False):
        bal = float(row.loan_balance_usd)
        noi = float(row.in_place_noi_usd)
        sec = str(row.sector)
        exit_cap = SECTOR_EXIT_CAPS.get(sec, 0.0625)
        est_val = noi / exit_cap

        max_dscr = noi / (lender_min_dscr * dc)
        max_dy = noi / lender_min_dy
        max_ltv = est_val * lender_max_ltv
        supportable = min(max_dscr, max_dy, max_ltv)
        refi_gap_usd = max(0.0, bal - supportable)
        refi_gap_pct = refi_gap_usd / bal
        cur_dy = noi / bal
        fwd_rent = float(row.pred_fwd_4q_rent_yoy)
        in_ss = bool(row.special_servicing_flag)

        # Quadrant classification: Good Real Estate vs Broken Capital Stack
        capital_broken = refi_gap_pct >= 0.10 or in_ss
        strong_submarket = fwd_rent >= 0.030 and sec != "office"
        weak_submarket = fwd_rent <= 0.015 or sec == "office"

        if capital_broken and strong_submarket:
            quadrant = "High-Conviction Rescue / Buy"
            tier = RiskTier.OPPORTUNITY
            # Potential basis discount (~15% below replacement/stabilized value on distressed recap)
            est_alpha_usd = est_val * 0.15
            action = (
                f"Source off-market via special servicer / borrower: offer ${refi_gap_usd/1e6:.1f}M "
                "rescue preferred equity or discounted note purchase ahead of maturity"
            )
        elif capital_broken and weak_submarket:
            quadrant = "Value Trap (Avoid)"
            tier = RiskTier.RED
            est_alpha_usd = 0.0
            action = "PASS — capital stack distress compounded by structural submarket / sector headwinds"
        elif capital_broken:
            quadrant = "Selective Recap Watchlist"
            tier = RiskTier.AMBER
            est_alpha_usd = est_val * 0.07
            action = "Underwrite strictly at wide discount to replacement cost; wait for basis reset"
        else:
            quadrant = "Healthy / Self-Refinancing"
            tier = RiskTier.GREEN
            est_alpha_usd = 0.0
            action = "No forced-seller catalyst; monitor standard brokered market"

        # Composite sourcing conviction score (0-100)
        conviction = float(
            np.clip(
                45.0 * min(1.0, refi_gap_pct / 0.25)
                + 40.0 * np.clip((fwd_rent + 0.02) / 0.11, 0.0, 1.0)
                + (15.0 if in_ss else 0.0)
                - (35.0 if sec == "office" else 0.0),
                0.0,
                100.0,
            )
        )

        mat_dt = pd.to_datetime(row.maturity_date).date()
        rows.append(
            {
                "cmbs_loan_id": row.cmbs_loan_id,
                "property_name": row.property_name,
                "sector": sec,
                "metro_name": row.metro_name,
                "cbsa_code": row.cbsa_code,
                "maturity_year": mat_dt.year,
                "maturity_date": mat_dt.isoformat(),
                "loan_balance_usd": bal,
                "est_property_value_usd": round(est_val, 0),
                "in_place_debt_yield": round(cur_dy, 4),
                "refi_gap_usd": round(refi_gap_usd, 0),
                "refi_gap_pct": round(refi_gap_pct, 4),
                "special_servicing_flag": in_ss,
                "pred_fwd_4q_rent_yoy": round(fwd_rent, 4),
                "sourcing_quadrant": quadrant,
                "conviction_score": round(conviction, 1),
                "est_basis_discount_usd": round(est_alpha_usd, 0),
                "risk_tier": tier.value,
            }
        )

        signals.append(
            GoldPredictionSignal(
                run_id=run_id,
                model_id="1.6_cmbs_distressed_sourcing",
                pillar=ModelPillar.ALPHA_DISCOVERY,
                entity_type="loan",
                entity_id=str(row.cmbs_loan_id),
                entity_name=str(row.property_name),
                sector=sec,
                as_of_date=as_of,
                horizon_quarters=max(1, (mat_dt - as_of).days // 90),
                metric_name="distressed_sourcing_conviction_score",
                point_estimate=round(conviction, 1),
                benchmark_value=50.0,
                alpha_or_gap=round(conviction - 50.0, 1),
                risk_tier=tier,
                primary_driver=(
                    f"{quadrant} | Refi Gap={refi_gap_pct*100:.0f}% (${refi_gap_usd/1e6:.1f}M) | "
                    f"Submarket Fwd Rent={fwd_rent*100:+.1f}% | DY={cur_dy*100:.1f}%"
                ),
                recommended_action=action,
                estimated_dollar_impact=round(est_alpha_usd, 2),
            )
        )

    detail_df = pd.DataFrame(rows).sort_values("conviction_score", ascending=False)
    buy_df = detail_df[detail_df["sourcing_quadrant"] == "High-Conviction Rescue / Buy"]
    trap_df = detail_df[detail_df["sourcing_quadrant"] == "Value Trap (Avoid)"]

    backtest = ModelBacktestMetric(
        run_id=run_id,
        model_id="1.6_cmbs_distressed_sourcing",
        pillar=ModelPillar.ALPHA_DISCOVERY,
        validation_method="Cross-Model Fusion (External CMBS Refi Gap x Model 2.1 Forward Rent)",
        n_folds=1,
        embargo_periods=0,
        primary_metric_name="high_conviction_rescue_pipeline_usd_b",
        primary_metric_value=round(float(buy_df["loan_balance_usd"].sum()) / 1e9, 2),
        baseline_metric_value=round(float(trap_df["loan_balance_usd"].sum()) / 1e9, 2),
        economic_lift_summary=(
            f"Isolates {len(buy_df)} High-Conviction Rescue Buy targets (${buy_df['loan_balance_usd'].sum()/1e9:.2f}B debt) "
            f"while filtering out {len(trap_df)} Value Traps (${trap_df['loan_balance_usd'].sum()/1e9:.2f}B)"
        ),
    )

    return {
        "signals": signals,
        "detail_df": detail_df,
        "backtest": backtest,
        "summary": {
            "rescue_target_count": len(buy_df),
            "rescue_debt_volume_usd": float(buy_df["loan_balance_usd"].sum()),
            "rescue_est_discount_usd": float(buy_df["est_basis_discount_usd"].sum()),
            "value_trap_count": len(trap_df),
        },
    }
