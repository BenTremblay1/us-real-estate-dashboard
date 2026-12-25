"""Models 3.2 & 3.3 — Senior Living Margin Optimizer & Causal Value-Add CapEx ROI (Pillar 3).

- Model 3.2 (Senior Living Acuity & Labor Margin Optimizer): Quantifies facility-level
  EBITDAR uplift from closing unbilled acuity care-fee capture gaps (vs. 92% peer benchmark)
  and reducing excess agency nurse payroll (vs. 6% target at 1.65x agency wage premium).
- Model 3.3 (Value-Add CapEx Causal Uplift — Difference-in-Differences): Separates true
  incremental renovation rent/NOI lift from rising market tide by matching renovated
  Value-Add properties against unrenovated same-sector controls over identical windows.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from pere_analytics.schemas.contracts import (
    GoldPredictionSignal,
    ModelBacktestMetric,
    ModelPillar,
    RiskTier,
)


def run_senior_margin_and_capex_roi(
    staged_dir: Path | str = "data/02_staged/synthetic",
    run_id: str = "run_latest",
) -> dict[str, Any]:
    """Run Senior Living Margin Optimizer (3.2) and Causal CapEx Diff-in-Diff (3.3)."""
    base = Path(staged_dir)
    props = pd.read_parquet(base / "properties.parquet")
    sl = pd.read_parquet(base / "senior_living_metrics.parquet")
    fins = pd.read_parquet(base / "financials.parquet")

    sl["period_end_date"] = pd.to_datetime(sl["period_end_date"]).dt.date
    fins["period_end_date"] = pd.to_datetime(fins["period_end_date"]).dt.date
    latest_dt = sl["period_end_date"].max()

    # --- Model 3.2: Senior Living Care-Fee Capture & Agency Labor Margin Optimizer ---
    latest_sl = (
        sl[sl["period_end_date"] == latest_dt]
        .merge(
            props[["property_master_id", "property_name", "fund_id", "sector", "metro_name", "gav_usd", "units_or_beds"]],
            on="property_master_id",
            how="left",
        )
        .copy()
    )
    target_capture = 0.92
    target_agency = 0.06
    agency_premium = 0.65  # Agency nurses cost ~65% more per hour than FTEs

    sl_margin_rows: list[dict[str, Any]] = []
    sl_signals: list[GoldPredictionSignal] = []

    for row in latest_sl.itertuples(index=False):
        # Institutional facility scale derived from GAV & 6.8% cap rate -> EGI (~3x EBITDAR)
        est_ebitdar = float(row.gav_usd) * 0.068
        est_rev = est_ebitdar / max(0.18, float(row.ebitdar_margin))
        est_payroll = est_rev * 0.36

        capture_gap = max(0.0, target_capture - float(row.care_fee_capture_pct))
        # Care fees represent ~22% of total Senior Living revenue; unbilled gap drops straight to EBITDAR
        acuity_ebitdar_lift = est_rev * 0.22 * (capture_gap / max(0.50, float(row.care_fee_capture_pct)))

        excess_agency = max(0.0, float(row.agency_labor_pct_of_payroll) - target_agency)
        labor_ebitdar_lift = est_payroll * excess_agency * (agency_premium / (1.0 + agency_premium))

        total_ebitdar_lift = acuity_ebitdar_lift + labor_ebitdar_lift
        lift_margin_bps = (total_ebitdar_lift / est_rev) * 10_000.0
        val_uplift = total_ebitdar_lift / 0.068

        tier = RiskTier.OPPORTUNITY if lift_margin_bps >= 220 else (RiskTier.AMBER if lift_margin_bps >= 100 else RiskTier.GREEN)
        sl_margin_rows.append(
            {
                "property_master_id": row.property_master_id,
                "property_name": row.property_name,
                "operator_name": row.operator_name,
                "metro_name": row.metro_name,
                "care_fee_capture_pct": float(row.care_fee_capture_pct),
                "agency_labor_pct": float(row.agency_labor_pct_of_payroll),
                "acuity_ebitdar_lift_usd": round(acuity_ebitdar_lift, 0),
                "labor_ebitdar_lift_usd": round(labor_ebitdar_lift, 0),
                "total_ebitdar_lift_usd": round(total_ebitdar_lift, 0),
                "margin_lift_bps": round(lift_margin_bps, 0),
                "capitalized_val_uplift_usd": round(val_uplift, 0),
                "risk_tier": tier.value,
            }
        )

        sl_signals.append(
            GoldPredictionSignal(
                run_id=run_id,
                model_id="3.2_senior_living_acuity_labor_margin",
                pillar=ModelPillar.OPERATIONAL_LEVERS,
                entity_type="property",
                entity_id=str(row.property_master_id),
                entity_name=str(row.property_name),
                fund_id=str(row.fund_id),
                sector=str(row.sector),
                as_of_date=latest_dt,
                horizon_quarters=4,
                metric_name="recoverable_ebitdar_margin_bps",
                point_estimate=round(lift_margin_bps, 1),
                benchmark_value=0.0,
                alpha_or_gap=round(lift_margin_bps, 1),
                risk_tier=tier,
                primary_driver=(
                    f"Care Capture={row.care_fee_capture_pct*100:.0f}% (vs 92% norm -> +${acuity_ebitdar_lift/1e6:.2f}M) | "
                    f"Agency={row.agency_labor_pct_of_payroll*100:.1f}% (vs 6% norm -> +${labor_ebitdar_lift/1e6:.2f}M)"
                ),
                recommended_action=(
                    "Run EHR acuity billing audit & convert contract nursing hours to FTE retention incentives"
                ),
                estimated_dollar_impact=round(val_uplift, 2),
            )
        )

    sl_margin_df = pd.DataFrame(sl_margin_rows).sort_values("total_ebitdar_lift_usd", ascending=False)

    # --- Model 3.3: Causal Value-Add CapEx ROI Uplift (Difference-in-Differences) ---
    va_props = props[props["fund_strategy"] == "value_add"].copy()
    va_fins = fins.merge(
        va_props[["property_master_id", "property_name", "fund_id", "sector", "metro_name", "gav_usd"]],
        on="property_master_id",
        how="inner",
    ).sort_values(["property_master_id", "period_end_date"])

    # Identify treated (renovated) vs control (unrenovated same-sector) properties
    ever_reno = va_fins.groupby("property_master_id")["renovated_flag"].any()
    treated_ids = set(ever_reno[ever_reno].index)
    control_ids = set(ever_reno[~ever_reno].index)

    capex_rows: list[dict[str, Any]] = []
    capex_signals: list[GoldPredictionSignal] = []

    for pid in sorted(treated_ids):
        p_df = va_fins[va_fins["property_master_id"] == pid].sort_values("period_end_date")
        sec = str(p_df["sector"].iloc[0])
        first_reno_dt = p_df.loc[p_df["renovated_flag"], "period_end_date"].min()
        pre_tr = p_df[p_df["period_end_date"] < first_reno_dt].tail(4)
        post_tr = p_df[p_df["period_end_date"] > first_reno_dt].head(4)
        if len(pre_tr) < 2 or len(post_tr) < 2:
            continue

        tr_pre_noi = float(pre_tr["noi_actual"].mean()) * 4.0
        tr_post_noi = float(post_tr["noi_actual"].mean()) * 4.0
        naive_noi_lift = tr_post_noi - tr_pre_noi
        naive_pct_chg = (tr_post_noi / tr_pre_noi) - 1.0

        # Matched same-sector unrenovated control change over the EXACT same pre/post dates
        ctrl_df = va_fins[(va_fins["property_master_id"].isin(control_ids)) & (va_fins["sector"] == sec)]
        if ctrl_df.empty:
            ctrl_df = va_fins[va_fins["property_master_id"].isin(control_ids)]
        ctrl_pre = ctrl_df[ctrl_df["period_end_date"].isin(pre_tr["period_end_date"])]["noi_actual"].mean()
        ctrl_post = ctrl_df[ctrl_df["period_end_date"].isin(post_tr["period_end_date"])]["noi_actual"].mean()
        ctrl_pct_chg = (ctrl_post / ctrl_pre) - 1.0 if ctrl_pre > 0 else 0.0

        # Causal Difference-in-Differences treatment effect!
        did_pct_lift = naive_pct_chg - ctrl_pct_chg
        causal_noi_lift = tr_pre_noi * did_pct_lift

        reno_capex = float(
            p_df[p_df["period_end_date"] >= first_reno_dt].head(3)["capex_spent"].sum()
        )
        reno_capex = max(reno_capex, float(p_df["gav_usd"].iloc[0]) * 0.02)
        naive_yoc = naive_noi_lift / reno_capex
        causal_yoc = causal_noi_lift / reno_capex

        if causal_yoc >= 0.14:
            tier = RiskTier.OPPORTUNITY
            action = "Scale renovation scope across remaining unrenovated units/buildings (high causal YoC)"
        elif causal_yoc < 0.07:
            tier = RiskTier.RED
            action = "Halt or value-engineer CapEx program—most apparent rent lift was market beta, not renovation ROI"
        else:
            tier = RiskTier.AMBER
            action = "Tighten CapEx unit scope; focus strictly on highest-payback amenity upgrades"

        capex_rows.append(
            {
                "property_master_id": pid,
                "property_name": str(p_df["property_name"].iloc[0]),
                "sector": sec,
                "metro_name": str(p_df["metro_name"].iloc[0]),
                "reno_capex_usd": round(reno_capex, 0),
                "naive_yoc_pct": round(naive_yoc * 100.0, 1),
                "causal_did_yoc_pct": round(causal_yoc * 100.0, 1),
                "market_beta_credit_pct": round((naive_yoc - causal_yoc) * 100.0, 1),
                "causal_noi_lift_usd": round(causal_noi_lift, 0),
                "risk_tier": tier.value,
            }
        )

        capex_signals.append(
            GoldPredictionSignal(
                run_id=run_id,
                model_id="3.3_value_add_capex_roi_uplift",
                pillar=ModelPillar.OPERATIONAL_LEVERS,
                entity_type="property",
                entity_id=pid,
                entity_name=str(p_df["property_name"].iloc[0]),
                fund_id=str(p_df["fund_id"].iloc[0]),
                sector=sec,
                as_of_date=latest_dt,
                horizon_quarters=4,
                metric_name="causal_did_yield_on_cost_pct",
                point_estimate=round(causal_yoc * 100.0, 2),
                benchmark_value=round(naive_yoc * 100.0, 2),
                alpha_or_gap=round((causal_yoc - 0.10) * 100.0, 2),
                risk_tier=tier,
                primary_driver=(
                    f"Causal DiD YoC={causal_yoc*100:.1f}% vs Naive Unadjusted={naive_yoc*100:.1f}% "
                    f"(Market beta inflated naive ROI by {(naive_yoc - causal_yoc)*100:+.1f} pts)"
                ),
                recommended_action=action,
                estimated_dollar_impact=round(abs(causal_noi_lift) / 0.058, 2),
            )
        )

    capex_df = pd.DataFrame(capex_rows).sort_values("causal_did_yoc_pct", ascending=False)
    total_sl_ebitdar = float(sl_margin_df["total_ebitdar_lift_usd"].sum())
    bad_capex_spend = float(capex_df.loc[capex_df["risk_tier"] == "red", "reno_capex_usd"].sum())

    bt_sl = ModelBacktestMetric(
        run_id=run_id,
        model_id="3.2_senior_living_acuity_labor_margin",
        pillar=ModelPillar.OPERATIONAL_LEVERS,
        validation_method="Peer-Benchmark Care Capture & Agency Wage Substitution Audit",
        n_folds=1,
        embargo_periods=0,
        primary_metric_name="recoverable_ebitdar_usd_m",
        primary_metric_value=round(total_sl_ebitdar / 1e6, 1),
        baseline_metric_value=0.0,
        economic_lift_summary=(
            f"Identifies +${total_sl_ebitdar/1e6:.1f}M/yr recoverable Senior Living EBITDAR "
            f"(+${total_sl_ebitdar/0.068/1e6:.0f}M value at 6.8% cap)"
        ),
    )
    bt_capex = ModelBacktestMetric(
        run_id=run_id,
        model_id="3.3_value_add_capex_roi_uplift",
        pillar=ModelPillar.OPERATIONAL_LEVERS,
        validation_method="Matched Same-Sector Difference-in-Differences Causal Uplift",
        n_folds=1,
        embargo_periods=0,
        primary_metric_name="low_roi_capex_flagged_usd_m",
        primary_metric_value=round(bad_capex_spend / 1e6, 1),
        baseline_metric_value=round(float(capex_df["naive_yoc_pct"].mean()) if len(capex_df) else 0.0, 1),
        economic_lift_summary=(
            f"Flags ${(bad_capex_spend)/1e6:.1f}M in sub-7% causal YoC Value-Add CapEx programs "
            f"(mean causal YoC={capex_df['causal_did_yoc_pct'].mean():.1f}% vs naive {capex_df['naive_yoc_pct'].mean():.1f}%)"
        ),
    )

    return {
        "sl_signals": sl_signals,
        "capex_signals": capex_signals,
        "sl_margin_df": sl_margin_df,
        "capex_df": capex_df,
        "backtests": [bt_sl, bt_capex],
    }
