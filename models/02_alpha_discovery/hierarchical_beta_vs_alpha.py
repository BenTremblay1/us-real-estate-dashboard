"""Model 2.2 — Hierarchical Market-Beta vs. Asset/Operator-Alpha Decomposer (v2).

Combines a true ``statsmodels.MixedLM`` Linear Mixed-Effects Panel Model (estimating
operator random intercepts & institutional variance components / Intraclass Correlation)
with Empirical-Bayes partial pooling (90% posterior credible intervals) so CIOs cleanly
separate market tide (submarket beta) from statistically credible JV Operator skill.
"""

from __future__ import annotations

import warnings
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from pere_analytics.schemas.contracts import (
    GoldPredictionSignal,
    ModelBacktestMetric,
    ModelPillar,
    RiskTier,
)


def _empirical_bayes_shrink(
    group_means: pd.Series,
    group_counts: pd.Series,
    within_var: float,
) -> tuple[pd.Series, pd.Series, float]:
    """Compute Empirical-Bayes posterior means & standard errors via partial pooling."""
    raw_var = float(group_means.var(ddof=1)) if len(group_means) > 1 else 0.0
    avg_sampling_var = float((within_var / group_counts).mean())
    tau_sq = max(1e-7, raw_var - avg_sampling_var)

    shrinkage = (group_counts * tau_sq) / (group_counts * tau_sq + within_var)
    grand_mean = float(group_means.mean())
    post_mean = shrinkage * group_means + (1.0 - shrinkage) * grand_mean
    post_se = np.sqrt((tau_sq * within_var) / (group_counts * tau_sq + within_var))
    return post_mean, post_se, tau_sq


def run_hierarchical_beta_vs_alpha(
    staged_dir: Path | str = "data/02_staged/synthetic",
    run_id: str = "run_latest",
) -> dict[str, Any]:
    """Fit statsmodels MixedLM + Empirical-Bayes hierarchical panel beta-vs-alpha decomposition."""
    base = Path(staged_dir)
    props = pd.read_parquet(base / "properties.parquet")
    fins = pd.read_parquet(base / "financials.parquet")
    submarkets = pd.read_parquet(base / "vendor_submarkets.parquet")

    fins["period_end_date"] = pd.to_datetime(fins["period_end_date"]).dt.date
    submarkets["period_end_date"] = pd.to_datetime(submarkets["period_end_date"]).dt.date

    fins = fins.sort_values(["property_master_id", "period_end_date"]).copy()
    fins["noi_qoq_growth"] = fins.groupby("property_master_id")["noi_actual"].pct_change()
    fins = fins.dropna(subset=["noi_qoq_growth"]).copy()
    fins["noi_qoq_growth"] = fins["noi_qoq_growth"].clip(-0.25, 0.25)

    panel = (
        fins.merge(
            props[
                [
                    "property_master_id",
                    "property_name",
                    "fund_id",
                    "sector",
                    "metro_name",
                    "submarket_id",
                    "asset_class",
                    "operator_id",
                    "operator_name",
                    "gav_usd",
                ]
            ],
            on="property_master_id",
            how="left",
        )
        .merge(
            submarkets[["submarket_id", "period_end_date", "effective_rent_growth_yoy"]],
            on=["submarket_id", "period_end_date"],
            how="left",
        )
    )

    # Stage 1: Remove Market Beta (Submarket quarterly effective rent tide + Sector-Quarter FE)
    panel["market_beta_qtr"] = panel["effective_rent_growth_yoy"].fillna(0.015) * 0.24
    sec_qtr_mean = panel.groupby(["sector", "period_end_date"])["noi_qoq_growth"].transform("mean")
    panel["beta_component"] = 0.65 * panel["market_beta_qtr"] + 0.35 * sec_qtr_mean
    panel["excess_over_beta"] = panel["noi_qoq_growth"] - panel["beta_component"]

    # Stage 2A: True statsmodels Linear Mixed-Effects Model (REML) in quarterly bps for numerical stability
    mixedlm_diag: dict[str, Any] = {"operator_icc_pct": 0.0, "operator_std_ann_bps": 0.0, "residual_std_ann_bps": 0.0}
    mixed_re_map: dict[str, float] = {}
    try:
        m_df = panel.dropna(subset=["excess_over_beta", "operator_id", "asset_class"]).copy()
        m_df["excess_bps"] = m_df["excess_over_beta"] * 10_000.0
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            md = smf.mixedlm("excess_bps ~ 1 + C(asset_class)", m_df, groups=m_df["operator_id"])
            mdf = md.fit(reml=True, method="powell")
            op_var = float(mdf.cov_re.iloc[0, 0])
            res_var = float(mdf.scale)
            icc = op_var / max(1e-12, op_var + res_var)
            mixedlm_diag = {
                "operator_icc_pct": round(icc * 100.0, 2),
                "operator_std_ann_bps": round(np.sqrt(max(0.0, op_var)) * 4.0, 1),
                "residual_std_ann_bps": round(np.sqrt(max(0.0, res_var)) * 4.0, 1),
            }
            mixed_re_map = {str(k): float(v.iloc[0]) / 10_000.0 for k, v in mdf.random_effects.items()}
    except (ValueError, RuntimeError, np.linalg.LinAlgError) as exc:
        mixedlm_diag["fallback_note"] = str(exc)

    # Stage 2B: Empirical-Bayes Hierarchical Partial Pooling for JV Operators (with 90% CI)
    op_stats = panel.groupby(["operator_id", "operator_name"]).agg(
        n_obs=("excess_over_beta", "count"),
        n_properties=("property_master_id", "nunique"),
        total_gav_usd=("gav_usd", lambda s: float(s.drop_duplicates().sum())),
        raw_noi_qtr=("noi_qoq_growth", "mean"),
        beta_qtr=("beta_component", "mean"),
        raw_excess_qtr=("excess_over_beta", "mean"),
        within_var=("excess_over_beta", "var"),
    ).reset_index()

    pooled_within_var_op = float(op_stats["within_var"].median())
    post_op_mean, post_op_se, _ = _empirical_bayes_shrink(
        op_stats["raw_excess_qtr"], op_stats["n_obs"], pooled_within_var_op
    )
    op_stats["eb_alpha_qtr"] = post_op_mean
    op_stats["mixedlm_re_ann_bps"] = (
        op_stats["operator_id"].map(mixed_re_map).fillna(post_op_mean) * 4.0 * 10_000.0
    ).round(1)
    op_stats["eb_alpha_ann_bps"] = (post_op_mean * 4.0 * 10_000.0).round(1)
    op_stats["eb_alpha_p10_bps"] = ((post_op_mean - 1.28 * post_op_se) * 4.0 * 10_000.0).round(1)
    op_stats["eb_alpha_p90_bps"] = ((post_op_mean + 1.28 * post_op_se) * 4.0 * 10_000.0).round(1)
    op_stats["raw_noi_ann_pct"] = (op_stats["raw_noi_qtr"] * 4.0).round(4)
    op_stats["beta_ann_pct"] = (op_stats["beta_qtr"] * 4.0).round(4)
    op_stats["credible_alpha_flag"] = np.where(
        op_stats["eb_alpha_p10_bps"] > 0,
        "Credible Outperformer",
        np.where(op_stats["eb_alpha_p90_bps"] < 0, "Credible Underperformer", "Inconclusive / Market Beta"),
    )
    op_stats = op_stats.sort_values("eb_alpha_ann_bps", ascending=False)

    # Stage 3: Residual Asset-Specific Alpha (net of both Submarket Beta AND Operator Skill)
    op_alpha_map = dict(zip(op_stats["operator_id"], op_stats["eb_alpha_qtr"]))
    panel["operator_alpha_qtr"] = panel["operator_id"].map(op_alpha_map).fillna(0.0)
    panel["asset_residual"] = panel["excess_over_beta"] - panel["operator_alpha_qtr"]

    asset_stats = panel.groupby(
        ["property_master_id", "property_name", "fund_id", "sector", "metro_name", "operator_name", "gav_usd"]
    ).agg(
        n_obs=("asset_residual", "count"),
        raw_noi_qtr=("noi_qoq_growth", "mean"),
        beta_qtr=("beta_component", "mean"),
        op_alpha_qtr=("operator_alpha_qtr", "mean"),
        raw_asset_res=("asset_residual", "mean"),
        within_var=("asset_residual", "var"),
    ).reset_index()

    pooled_within_var_asset = float(asset_stats["within_var"].median())
    post_a_mean, post_a_se, _ = _empirical_bayes_shrink(
        asset_stats["raw_asset_res"], asset_stats["n_obs"], pooled_within_var_asset
    )
    asset_stats["asset_alpha_ann_bps"] = (post_a_mean * 4.0 * 10_000.0).round(1)
    asset_stats["total_alpha_ann_bps"] = ((post_a_mean + asset_stats["op_alpha_qtr"]) * 4.0 * 10_000.0).round(1)
    asset_stats["alpha_p10_bps"] = ((post_a_mean - 1.28 * post_a_se) * 4.0 * 10_000.0).round(1)
    asset_stats["alpha_p90_bps"] = ((post_a_mean + 1.28 * post_a_se) * 4.0 * 10_000.0).round(1)
    asset_stats = asset_stats.sort_values("total_alpha_ann_bps", ascending=False)

    latest_dt = panel["period_end_date"].max()
    signals: list[GoldPredictionSignal] = []

    for row in op_stats.itertuples(index=False):
        abps = float(row.eb_alpha_ann_bps)
        p10 = float(row.eb_alpha_p10_bps)
        p90 = float(row.eb_alpha_p90_bps)
        est_val_impact = (abps / 10_000.0) * float(row.total_gav_usd)
        if p10 > 0:
            tier = RiskTier.OPPORTUNITY
            action = "Expand JV capital allocation & assign turnaround facilities from lagging operators"
        elif p90 < 0:
            tier = RiskTier.RED
            action = "Trigger JV operator performance review, renegotiate promote/fees, or transition management"
        elif abps < -25:
            tier = RiskTier.AMBER
            action = "Monitor quarterly NOI attribution; audit expense controls vs. submarket peers"
        else:
            tier = RiskTier.GREEN
            action = "Performing in line with submarket beta; retain current mandate"

        signals.append(
            GoldPredictionSignal(
                run_id=run_id,
                model_id="2.2_hierarchical_beta_vs_alpha",
                pillar=ModelPillar.ALPHA_DISCOVERY,
                entity_type="operator",
                entity_id=str(row.operator_id),
                entity_name=str(row.operator_name),
                as_of_date=latest_dt,
                horizon_quarters=4,
                metric_name="credible_operator_alpha_ann_bps",
                point_estimate=abps,
                lower_bound_p10=p10,
                upper_bound_p90=p90,
                benchmark_value=0.0,
                alpha_or_gap=abps,
                risk_tier=tier,
                primary_driver=(
                    f"{row.credible_alpha_flag} | MixedLM={row.mixedlm_re_ann_bps:+.0f}bps, "
                    f"Raw NOI={row.raw_noi_ann_pct*100:+.1f}%/yr vs Beta={row.beta_ann_pct*100:+.1f}%/yr"
                ),
                recommended_action=action,
                estimated_dollar_impact=round(abs(est_val_impact), 2),
            )
        )

    raw_rank = op_stats["raw_noi_ann_pct"].rank(ascending=False)
    alpha_rank = op_stats["eb_alpha_ann_bps"].rank(ascending=False)
    rank_corr = float(raw_rank.corr(alpha_rank, method="spearman"))
    credible_count = int((op_stats["credible_alpha_flag"] != "Inconclusive / Market Beta").sum())

    backtest = ModelBacktestMetric(
        run_id=run_id,
        model_id="2.2_hierarchical_beta_vs_alpha",
        pillar=ModelPillar.ALPHA_DISCOVERY,
        validation_method="statsmodels MixedLM (REML) + Empirical-Bayes Partial Pooling (90% CI)",
        n_folds=1,
        embargo_periods=0,
        primary_metric_name="credible_operators_isolated",
        primary_metric_value=float(credible_count),
        baseline_metric_value=round(rank_corr, 3),
        economic_lift_summary=(
            f"MixedLM Operator ICC={mixedlm_diag['operator_icc_pct']:.1f}% | Isolates "
            f"{credible_count}/{len(op_stats)} credible alpha/drag JV operators (Raw-vs-Alpha rho={rank_corr:.2f})"
        ),
    )

    return {
        "signals": signals,
        "operator_df": op_stats,
        "asset_df": asset_stats,
        "mixedlm_diagnostics": mixedlm_diag,
        "backtest": backtest,
    }
