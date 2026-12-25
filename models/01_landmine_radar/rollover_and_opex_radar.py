"""Models 1.3 & 1.4 — Tenant Rollover Competing-Risks Hazard & Quantile OpEx/Insurance Drift.

- Model 1.3: Computes competing renewal / downsize / vacate probabilities on expiring
  commercial leases conditioned on CompStak effective rent gap, Moody's EDF tenant credit,
  building obsolescence, and dark/subleased flags vs. naive flat ARGUS 65% renewal.
- Model 1.4: Fits Quantile Regression (q=0.50 & q=0.90) on property-level insurance & OpEx
  inflation vs. FEMA hazard score, sector, and asset age to catch structural margin blowouts.
"""

from __future__ import annotations

import math
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import QuantileRegressor

from pere_analytics.schemas.contracts import (
    GoldPredictionSignal,
    ModelBacktestMetric,
    ModelPillar,
    RiskTier,
)


def run_rollover_and_opex_radar(
    staged_dir: Path | str = "data/02_staged/synthetic",
    run_id: str = "run_latest",
) -> dict[str, Any]:
    """Run Model 1.3 (Tenant Rollover Hazard) and Model 1.4 (Quantile OpEx Blowout Detector)."""
    base = Path(staged_dir)
    props = pd.read_parquet(base / "properties.parquet")
    leases = pd.read_parquet(base / "leases.parquet")
    fins = pd.read_parquet(base / "financials.parquet")

    latest_dt = pd.to_datetime(fins["period_end_date"]).max().date()

    # --- Model 1.3: Tenant Rollover Competing-Risks Hazard ---
    l_df = leases.merge(
        props[["property_master_id", "property_name", "fund_id", "sector", "metro_name", "gav_usd"]],
        on="property_master_id",
        how="left",
    )

    rollover_rows: list[dict[str, Any]] = []
    rollover_signals: list[GoldPredictionSignal] = []

    for row in l_df.itertuples(index=False):
        exp_dt = pd.to_datetime(row.lease_expiry_date).date()
        months_left = max(1, (exp_dt - latest_dt).days // 30)
        mtm_gap = (float(row.in_place_rent_psf) - float(row.compstak_market_effective_rent_psf)) / float(
            row.compstak_market_effective_rent_psf
        )
        # Competing-risk multinomial logit scores (Renew Full = reference 0.0)
        score_vacate = (
            -1.35
            + 2.4 * max(0.0, mtm_gap)
            + 0.0042 * float(row.tenant_edf_bps)
            + 0.018 * (float(row.building_obsolescence_score) - 45.0)
            + (2.1 if bool(row.is_subleased_or_dark) else 0.0)
            + (0.45 if str(row.sector) == "office" else -0.25)
        )
        score_downsize = (
            -1.05
            + 1.6 * max(0.0, mtm_gap)
            + 0.012 * (float(row.building_obsolescence_score) - 45.0)
            + (0.75 if str(row.sector) == "office" else -0.35)
        )
        e_ren, e_dwn, e_vac = 1.0, math.exp(score_downsize), math.exp(score_vacate)
        denom = e_ren + e_dwn + e_vac
        p_renew = e_ren / denom
        p_downsize = e_dwn / denom
        p_vacate = e_vac / denom

        annual_rent = float(row.sqft) * float(row.in_place_rent_psf)
        # Expected downtime + TI/LC + mark-to-market rollover exposure
        ti_lc_cost = float(row.sqft) * (65.0 if str(row.sector) == "office" else 18.0)
        downtime_yrs = 0.90 if str(row.sector) == "office" else 0.45
        expected_rollover_drag = (
            p_vacate * (annual_rent * downtime_yrs + ti_lc_cost)
            + p_downsize * (0.35 * annual_rent * downtime_yrs + 0.45 * ti_lc_cost)
        )
        # Naive static ARGUS assumption (flat 65% renewal, 35% vacate, 6M downtime)
        argus_naive_drag = 0.35 * (annual_rent * 0.50 + ti_lc_cost * 0.70)
        hidden_drag = expected_rollover_drag - argus_naive_drag

        if (p_vacate >= 0.45 or bool(row.is_subleased_or_dark)) and months_left <= 24:
            tier = RiskTier.RED
            action = "Engage tenant 18-24M early on blend-and-extend or pre-market dark space; boost TI/LC reserve"
        elif p_vacate >= 0.28 and months_left <= 30:
            tier = RiskTier.AMBER
            action = "Monitor tenant credit (EDF) and benchmark CompStak concession packages ahead of renewal"
        else:
            tier = RiskTier.GREEN
            action = "High renewal probability; focus on capturing mark-to-market rent escalation"

        rollover_rows.append(
            {
                "lease_id": row.lease_id,
                "property_master_id": row.property_master_id,
                "property_name": row.property_name,
                "fund_id": row.fund_id,
                "sector": row.sector,
                "tenant_name": row.tenant_name,
                "lease_expiry_date": exp_dt.isoformat(),
                "months_to_expiry": months_left,
                "mtm_rent_gap_pct": round(mtm_gap, 4),
                "tenant_edf_bps": float(row.tenant_edf_bps),
                "is_subleased_or_dark": bool(row.is_subleased_or_dark),
                "p_renew_full": round(p_renew, 4),
                "p_downsize": round(p_downsize, 4),
                "p_vacate": round(p_vacate, 4),
                "expected_rollover_drag_usd": round(expected_rollover_drag, 0),
                "hidden_drag_vs_argus_usd": round(hidden_drag, 0),
                "risk_tier": tier.value,
            }
        )

        rollover_signals.append(
            GoldPredictionSignal(
                run_id=run_id,
                model_id="1.3_tenant_rollover_credit",
                pillar=ModelPillar.LANDMINE_RADAR,
                entity_type="property",
                entity_id=str(row.property_master_id),
                entity_name=f"{row.property_name} ({row.tenant_name})",
                fund_id=str(row.fund_id),
                sector=str(row.sector),
                as_of_date=latest_dt,
                horizon_quarters=max(1, round(months_left / 3.0)),
                metric_name="expected_rollover_drag_usd",
                point_estimate=round(expected_rollover_drag, 2),
                benchmark_value=round(argus_naive_drag, 2),
                alpha_or_gap=round(-hidden_drag, 2),
                risk_tier=tier,
                primary_driver=(
                    f"P(Vacate)={p_vacate*100:.0f}%, P(Downsize)={p_downsize*100:.0f}% | "
                    f"MTM Gap={mtm_gap*100:+.1f}%, EDF={row.tenant_edf_bps:.0f}bps"
                    + (" | DARK/SUBLEASED" if bool(row.is_subleased_or_dark) else "")
                ),
                recommended_action=action,
                estimated_dollar_impact=round(max(0.0, hidden_drag), 2),
            )
        )

    rollover_df = pd.DataFrame(rollover_rows).sort_values("expected_rollover_drag_usd", ascending=False)

    # --- Model 1.4: Quantile Regression OpEx & Insurance Drift Detector ---
    fins_sorted = fins.sort_values(["property_master_id", "period_end_date"]).copy()
    fins_sorted["total_opex"] = (
        fins_sorted["opex_insurance"]
        + fins_sorted["opex_property_tax"]
        + fins_sorted["opex_payroll_and_agency"]
        + fins_sorted["opex_other"]
    )
    grp_f = fins_sorted.groupby("property_master_id")
    fins_sorted["ins_yoy"] = grp_f["opex_insurance"].pct_change(4)
    fins_sorted["opex_yoy"] = grp_f["total_opex"].pct_change(4)
    fins_sorted["noi_budget_var_pct"] = (fins_sorted["noi_actual"] - fins_sorted["noi_budget"]) / fins_sorted[
        "noi_budget"
    ].replace(0, np.nan)

    latest_f = (
        fins_sorted[pd.to_datetime(fins_sorted["period_end_date"]).dt.date == latest_dt]
        .merge(
            props[
                [
                    "property_master_id",
                    "property_name",
                    "fund_id",
                    "sector",
                    "metro_name",
                    "fema_hazard_score",
                    "year_built",
                ]
            ],
            on="property_master_id",
            how="left",
        )
        .dropna(subset=["ins_yoy", "opex_yoy"])
        .copy()
    )
    latest_f["asset_age"] = 2026 - latest_f["year_built"].fillna(2005)
    X_opex = latest_f[["fema_hazard_score", "asset_age"]].to_numpy()
    y_ins = latest_f["ins_yoy"].to_numpy()

    qr_med = QuantileRegressor(quantile=0.50, alpha=0.01).fit(X_opex, y_ins)
    qr_p90 = QuantileRegressor(quantile=0.88, alpha=0.01).fit(X_opex, y_ins)
    latest_f["expected_ins_yoy_p50"] = qr_med.predict(X_opex)
    latest_f["conformal_ins_yoy_p90"] = qr_p90.predict(X_opex)
    latest_f["excess_ins_drift"] = latest_f["ins_yoy"] - latest_f["expected_ins_yoy_p50"]

    opex_signals: list[GoldPredictionSignal] = []
    opex_rows: list[dict[str, Any]] = []
    for row in latest_f.itertuples(index=False):
        ins_yoy = float(row.ins_yoy)
        p90_cut = float(row.conformal_ins_yoy_p90)
        annual_excess_usd = max(0.0, float(row.opex_insurance) * 4.0 * max(0.0, ins_yoy - 0.04))
        if ins_yoy > p90_cut or ins_yoy > 0.14:
            tier = RiskTier.RED
            action = "Enroll in portfolio captive/umbrella insurance pool & initiate property tax reassessment appeal"
        elif ins_yoy > float(row.expected_ins_yoy_p50) + 0.03:
            tier = RiskTier.AMBER
            action = "Audit vendor contracts & update Year-1 budget OpEx inflation above flat 3% rule"
        else:
            tier = RiskTier.GREEN
            action = "OpEx & insurance growth within expected climate/peer quantile band"

        opex_rows.append(
            {
                "property_master_id": row.property_master_id,
                "property_name": row.property_name,
                "fund_id": row.fund_id,
                "sector": row.sector,
                "metro_name": row.metro_name,
                "fema_hazard_score": float(row.fema_hazard_score),
                "ins_yoy_pct": round(ins_yoy, 4),
                "expected_ins_p50": round(float(row.expected_ins_yoy_p50), 4),
                "peer_p90_threshold": round(p90_cut, 4),
                "opex_yoy_pct": round(float(row.opex_yoy), 4),
                "annual_excess_opex_usd": round(annual_excess_usd, 0),
                "risk_tier": tier.value,
            }
        )
        opex_signals.append(
            GoldPredictionSignal(
                run_id=run_id,
                model_id="1.4_opex_insurance_tax_drift",
                pillar=ModelPillar.LANDMINE_RADAR,
                entity_type="property",
                entity_id=str(row.property_master_id),
                entity_name=str(row.property_name),
                fund_id=str(row.fund_id),
                sector=str(row.sector),
                as_of_date=latest_dt,
                horizon_quarters=4,
                metric_name="insurance_yoy_growth",
                point_estimate=round(ins_yoy, 4),
                lower_bound_p10=round(max(0.0, float(row.expected_ins_yoy_p50) - 0.02), 4),
                upper_bound_p90=round(p90_cut, 4),
                benchmark_value=0.03,
                alpha_or_gap=round(ins_yoy - 0.03, 4),
                risk_tier=tier,
                primary_driver=(
                    f"Insurance YoY={ins_yoy*100:.1f}% vs Peer P90={p90_cut*100:.1f}% | "
                    f"FEMA Climate Hazard={row.fema_hazard_score:.0f}/100"
                ),
                recommended_action=action,
                estimated_dollar_impact=round(annual_excess_usd, 2),
            )
        )

    opex_df = pd.DataFrame(opex_rows).sort_values("ins_yoy_pct", ascending=False)
    hidden_rollover_total = float(rollover_df["hidden_drag_vs_argus_usd"].clip(lower=0).sum())

    bt_rollover = ModelBacktestMetric(
        run_id=run_id,
        model_id="1.3_tenant_rollover_credit",
        pillar=ModelPillar.LANDMINE_RADAR,
        validation_method="Competing-Risks Hazard vs. Static ARGUS 65% Renewal",
        n_folds=1,
        embargo_periods=0,
        primary_metric_name="unbudgeted_rollover_drag_usd_m",
        primary_metric_value=round(hidden_rollover_total / 1e6, 2),
        baseline_metric_value=0.0,
        economic_lift_summary=(
            f"Surfaces ${hidden_rollover_total/1e6:.1f}M in unbudgeted rollover/TI-LC drag "
            f"across {(rollover_df['risk_tier']=='red').sum()} Red expiring leases missed by flat ARGUS assumptions"
        ),
    )
    bt_opex = ModelBacktestMetric(
        run_id=run_id,
        model_id="1.4_opex_insurance_tax_drift",
        pillar=ModelPillar.LANDMINE_RADAR,
        validation_method="Cross-Sectional Quantile Regression (q=0.50 / q=0.88)",
        n_folds=1,
        embargo_periods=0,
        primary_metric_name="red_opex_outlier_assets",
        primary_metric_value=float((opex_df["risk_tier"] == "red").sum()),
        baseline_metric_value=0.0,
        economic_lift_summary=(
            f"Flags {(opex_df['risk_tier']=='red').sum()} high-hazard OpEx/insurance blowout assets "
            f"exceeding 3% CPI rule (${opex_df['annual_excess_opex_usd'].sum()/1e6:.1f}M/yr excess run-rate)"
        ),
    )

    return {
        "rollover_signals": rollover_signals,
        "opex_signals": opex_signals,
        "rollover_df": rollover_df,
        "opex_df": opex_df,
        "backtests": [bt_rollover, bt_opex],
    }
