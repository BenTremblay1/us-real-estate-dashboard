"""Model 4.1 — IC Underwriting Bias Audit & ARGUS Reality-Check Engine (Pillar 4).

Turns historical Investment Committee acquisition models, budgets, and ARGUS Enterprise
DCFs into a self-correcting institutional moat by:
  1. Decomposing realized `Actual - Underwritten` errors across vintages, sectors, and
     deal teams into Exogenous Macro Surprise vs. Systematic Internal Bias.
  2. Computing bias-adjusted probabilistic P10 / P50 / P90 Cash-Flow-at-Risk IRR bands
     for active deals and flagging aggressive ARGUS assumptions before IC approval.
"""

from __future__ import annotations

from datetime import date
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


def run_ic_bias_and_argus_audit(
    staged_dir: Path | str = "data/02_staged/synthetic",
    run_id: str = "run_latest",
    as_of: date | None = None,
) -> dict[str, Any]:
    """Audit systematic IC underwriting bias by Deal Team & Sector and score active ARGUS marks."""
    base = Path(staged_dir)
    uw = pd.read_parquet(base / "underwriting_archive.parquet")
    props = pd.read_parquet(base / "properties.parquet")
    fins = pd.read_parquet(base / "financials.parquet")

    as_of_date = as_of or pd.to_datetime(fins["period_end_date"]).max().date()

    df = uw.merge(
        props[["property_master_id", "property_name", "metro_name", "gav_usd"]],
        on="property_master_id",
        how="left",
    ).copy()

    # Variance decomposition: Positive exit_cap_err_bps => underwrote TOO TIGHT an exit cap!
    df["exit_cap_err_bps"] = (df["exit_cap_rate_actual_or_mark"] - df["exit_cap_rate_uw"]) * 10_000.0
    # Raw Yr-2 rent error vs Macro-adjusted INTERNAL rent optimism bias!
    df["yr2_rent_raw_err_bps"] = (df["yr2_rent_growth_actual"] - df["yr2_rent_growth_uw"]) * 10_000.0
    df["yr2_rent_internal_bias_bps"] = (
        (df["yr2_rent_growth_actual"] - df["market_rent_surprise_pct"]) - df["yr2_rent_growth_uw"]
    ) * 10_000.0
    df["yr2_opex_err_bps"] = (df["yr2_opex_growth_actual"] - df["yr2_opex_growth_uw"]) * 10_000.0
    df["capex_overrun_pct"] = (df["capex_actual_usd"] / df["capex_budget_usd"].replace(0, np.nan) - 1.0) * 100.0
    df["irr_miss_bps"] = (df["realized_or_projected_irr"] - df["target_irr_uw"]) * 10_000.0

    # 1. Deal Team Systematic Bias Scorecard
    team_audit = (
        df.groupby("deal_team", as_index=False)
        .agg(
            n_deals=("deal_id", "count"),
            total_gav_b=("gav_usd", lambda s: round(float(s.sum()) / 1e9, 1)),
            avg_exit_cap_miss_bps=("exit_cap_err_bps", "mean"),
            avg_rent_internal_bias_bps=("yr2_rent_internal_bias_bps", "mean"),
            avg_opex_understatement_bps=("yr2_opex_err_bps", "mean"),
            avg_capex_overrun_pct=("capex_overrun_pct", "mean"),
            avg_irr_miss_bps=("irr_miss_bps", "mean"),
            irr_err_std_bps=("irr_miss_bps", "std"),
        )
        .sort_values("avg_irr_miss_bps")
    )

    # 2. Sector Calibration Scorecard
    sector_audit = (
        df.groupby("sector", as_index=False)
        .agg(
            n_deals=("deal_id", "count"),
            avg_exit_cap_miss_bps=("exit_cap_err_bps", "mean"),
            avg_rent_internal_bias_bps=("yr2_rent_internal_bias_bps", "mean"),
            avg_opex_understatement_bps=("yr2_opex_err_bps", "mean"),
            avg_irr_miss_bps=("irr_miss_bps", "mean"),
            p10_irr_pct=("realized_or_projected_irr", lambda s: round(float(np.percentile(s, 10)) * 100.0, 1)),
            p50_irr_pct=("realized_or_projected_irr", lambda s: round(float(np.percentile(s, 50)) * 100.0, 1)),
            p90_irr_pct=("realized_or_projected_irr", lambda s: round(float(np.percentile(s, 90)) * 100.0, 1)),
        )
        .sort_values("avg_irr_miss_bps")
    )

    # 3. Calibrated Probabilistic CFaR IRR check for each deal (out-of-vintage bias shrinkage)
    team_bias_map = dict(zip(team_audit["deal_team"], team_audit["avg_irr_miss_bps"]))
    team_sd_map = dict(zip(team_audit["deal_team"], team_audit["irr_err_std_bps"].fillna(250.0)))

    df["calibrated_irr_p50_pct"] = np.round(
        (df["target_irr_uw"] + df["deal_team"].map(team_bias_map) / 10_000.0) * 100.0, 2
    )
    df["calibrated_irr_p10_pct"] = np.round(
        df["calibrated_irr_p50_pct"] - 1.28 * (df["deal_team"].map(team_sd_map) / 100.0), 2
    )
    df["calibrated_irr_p90_pct"] = np.round(
        df["calibrated_irr_p50_pct"] + 1.28 * (df["deal_team"].map(team_sd_map) / 100.0), 2
    )

    # Walk-forward vintage calibration test: Does applying prior-vintage bias correction reduce IRR forecast RMSE?
    df_sorted = df.sort_values("vintage_year")
    vintages = sorted(df_sorted["vintage_year"].unique())
    raw_errs: list[float] = []
    cal_errs: list[float] = []
    for vy in vintages[2:]:
        hist = df_sorted[df_sorted["vintage_year"] < vy]
        curr = df_sorted[df_sorted["vintage_year"] == vy]
        prior_bias = hist.groupby("deal_team")["irr_miss_bps"].mean().to_dict()
        global_bias = float(hist["irr_miss_bps"].mean())
        for row in curr.itertuples(index=False):
            actual_irr = float(row.realized_or_projected_irr)
            uw_irr = float(row.target_irr_uw)
            adj = prior_bias.get(str(row.deal_team), global_bias) / 10_000.0
            raw_errs.append((actual_irr - uw_irr) ** 2)
            cal_errs.append((actual_irr - (uw_irr + adj)) ** 2)

    raw_rmse_bps = float(np.sqrt(np.mean(raw_errs)) * 10_000.0) if raw_errs else 0.0
    cal_rmse_bps = float(np.sqrt(np.mean(cal_errs)) * 10_000.0) if cal_errs else 0.0

    signals: list[GoldPredictionSignal] = []
    for row in team_audit.itertuples(index=False):
        miss = float(row.avg_irr_miss_bps)
        exit_b = float(row.avg_exit_cap_miss_bps)
        rent_b = float(row.avg_rent_internal_bias_bps)
        opex_b = float(row.avg_opex_understatement_bps)
        if miss <= -220 or exit_b >= 80:
            tier = RiskTier.RED
            action = (
                f"Require mandatory +{exit_b:.0f} bps exit-cap haircut & +{opex_b:.0f} bps OpEx buffer "
                "on all new IC memos from this team"
            )
        elif miss <= -100:
            tier = RiskTier.AMBER
            action = "Enforce Pre-IC ARGUS Reality-Check card comparing Yr-2 rent & exit cap to historical P50"
        else:
            tier = RiskTier.GREEN
            action = "Well-calibrated underwriting track record; use assumptions as firm baseline"

        signals.append(
            GoldPredictionSignal(
                run_id=run_id,
                model_id="4.1_ic_bias_audit_argus_reality_check",
                pillar=ModelPillar.UNDERWRITING_CALIBRATION,
                entity_type="fund",
                entity_id=f"TEAM-{str(row.deal_team).upper().replace(' ', '_')}",
                entity_name=f"Deal Team: {row.deal_team}",
                as_of_date=as_of_date,
                horizon_quarters=12,
                metric_name="systematic_irr_bias_bps",
                point_estimate=round(miss, 1),
                lower_bound_p10=round(miss - 1.28 * float(row.irr_err_std_bps), 1),
                upper_bound_p90=round(miss + 1.28 * float(row.irr_err_std_bps), 1),
                benchmark_value=0.0,
                alpha_or_gap=round(miss, 1),
                risk_tier=tier,
                primary_driver=(
                    f"Exit Cap Miss={exit_b:+.0f}bps | Internal Yr-2 Rent Optimism={rent_b:+.0f}bps | "
                    f"OpEx Understatement={opex_b:+.0f}bps | CapEx Overrun={row.avg_capex_overrun_pct:+.1f}%"
                ),
                recommended_action=action,
                estimated_dollar_impact=round(abs(miss) / 10_000.0 * float(row.total_gav_b) * 1e9 * 0.25, 2),
            )
        )

    backtest = ModelBacktestMetric(
        run_id=run_id,
        model_id="4.1_ic_bias_audit_argus_reality_check",
        pillar=ModelPillar.UNDERWRITING_CALIBRATION,
        validation_method="Out-of-Vintage Expanding Bias Calibration Backtest",
        n_folds=max(1, len(vintages) - 2),
        embargo_periods=1,
        primary_metric_name="calibrated_irr_rmse_bps",
        primary_metric_value=round(cal_rmse_bps, 0),
        baseline_metric_value=round(raw_rmse_bps, 0),
        economic_lift_summary=(
            f"Out-of-vintage bias calibration cuts IRR forecast RMSE from {raw_rmse_bps:.0f} bps to "
            f"{cal_rmse_bps:.0f} bps ({(1 - cal_rmse_bps/max(1.0, raw_rmse_bps))*100:.1f}% tighter IC accuracy)"
        ),
    )

    return {
        "signals": signals,
        "team_audit_df": team_audit,
        "sector_audit_df": sector_audit,
        "deal_audit_df": df,
        "backtest": backtest,
    }
