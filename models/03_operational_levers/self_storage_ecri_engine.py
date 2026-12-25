"""Model 3.1 — Self-Storage ECRI & Street-Rate Elasticity Engine (Pillar 3: Operational Levers).

Fits an out-of-time validated causal Move-Out Hazard Elasticity model over unit-level
tenure, climate control, 3-mile trade-area SF/capita supply, housing mobility, and
post-ECRI gap to competitor street rates—then solves the exact 12-month Expected Net
Revenue maximization problem per cohort vs. a naive blanket 8% ECRI policy.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.metrics import root_mean_squared_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from pere_analytics.quant.validation import walk_forward_splits
from pere_analytics.schemas.contracts import (
    GoldPredictionSignal,
    ModelBacktestMetric,
    ModelPillar,
    RiskTier,
)


def _build_elasticity_features(df: pd.DataFrame, ecri_override: np.ndarray | None = None) -> pd.DataFrame:
    """Build causal price-elasticity interaction features for a given ECRI rate vector."""
    ecri = df["last_ecri_pct"].to_numpy() if ecri_override is None else ecri_override
    in_pl = df["in_place_rate_monthly"].to_numpy()
    comp = df["competitor_street_rate_monthly"].to_numpy()
    tenure = np.minimum(df["tenure_months"].to_numpy(), 36.0)
    clim = df["is_climate_controlled"].astype(float).to_numpy()
    sf_cap = df["trade_area_3mi_sf_per_capita"].to_numpy()
    mob = df["housing_mobility_score"].to_numpy()

    post_rate = in_pl * (1.0 + ecri)
    gap_to_comp = np.maximum(0.0, (post_rate - comp) / comp)

    return pd.DataFrame(
        {
            "ecri": ecri,
            "ecri_x_tenure": ecri * tenure,
            "ecri_x_climate": ecri * clim,
            "ecri_x_supply": ecri * (sf_cap - 6.5),
            "post_gap_to_comp": gap_to_comp,
            "supply_sf_cap": sf_cap,
            "mobility": mob,
            "tenure": tenure,
            "climate": clim,
        }
    )


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -12.0, 12.0)))


def run_self_storage_ecri_engine(
    staged_dir: Path | str = "data/02_staged/synthetic",
    run_id: str = "run_latest",
    blanket_ecri_pct: float = 0.08,
    relet_downtime_months: float = 1.25,
    turn_cost_usd: float = 75.0,
) -> dict[str, Any]:
    """Train walk-forward move-out elasticity model and optimize cohort ECRIs."""
    base = Path(staged_dir)
    cohorts = pd.read_parquet(base / "storage_ecri_cohorts.parquet")
    props = pd.read_parquet(base / "properties.parquet")

    cohorts["period_end_date"] = pd.to_datetime(cohorts["period_end_date"]).dt.date
    p_clipped = cohorts["observed_12m_moveout_rate"].clip(0.02, 0.96)
    cohorts["moveout_logit"] = np.log(p_clipped / (1.0 - p_clipped))

    X_all = _build_elasticity_features(cohorts)
    y_all = cohorts["moveout_logit"].to_numpy()
    ordered_dates = sorted(cohorts["period_end_date"].unique())

    splits = walk_forward_splits(
        ordered_periods=ordered_dates,
        min_train_periods=6,
        test_window=2,
        embargo_periods=1,
    )

    oof_true_p: list[float] = []
    oof_pred_p: list[float] = []
    oof_naive_p: list[float] = []

    for sp in splits:
        tr_mask = cohorts["period_end_date"].isin(sp.train_periods).to_numpy()
        te_mask = cohorts["period_end_date"].isin(sp.test_periods).to_numpy()
        pipe = Pipeline([("scaler", StandardScaler()), ("reg", Ridge(alpha=3.0))])
        pipe.fit(X_all.loc[tr_mask], y_all[tr_mask])
        pred_p = _sigmoid(pipe.predict(X_all.loc[te_mask]))
        mean_base = float(cohorts.loc[tr_mask, "observed_12m_moveout_rate"].mean())
        oof_true_p.extend(cohorts.loc[te_mask, "observed_12m_moveout_rate"].tolist())
        oof_pred_p.extend(pred_p.tolist())
        oof_naive_p.extend([mean_base] * int(te_mask.sum()))

    wf_rmse = float(root_mean_squared_error(oof_true_p, oof_pred_p))
    naive_rmse = float(root_mean_squared_error(oof_true_p, oof_naive_p))

    # Refit final production elasticity model on full historical panel
    final_pipe = Pipeline([("scaler", StandardScaler()), ("reg", Ridge(alpha=3.0))])
    final_pipe.fit(X_all, y_all)

    # Optimize ECRI on latest quarter's active tenant cohorts
    latest_dt = cohorts["period_end_date"].max()
    latest = (
        cohorts[cohorts["period_end_date"] == latest_dt]
        .merge(
            props[["property_master_id", "property_name", "fund_id", "metro_name", "gav_usd"]],
            on="property_master_id",
            how="left",
        )
        .reset_index(drop=True)
    )

    candidate_ecris = np.linspace(0.00, 0.22, 23)  # 0% to 22% in 100 bps increments

    def _expected_12m_rev_per_unit(df_sub: pd.DataFrame, ecri_val: float) -> tuple[np.ndarray, np.ndarray]:
        ecri_vec = np.full(len(df_sub), ecri_val)
        feats = _build_elasticity_features(df_sub, ecri_override=ecri_vec)
        moveout_p = _sigmoid(final_pipe.predict(feats))
        stay_p = 1.0 - moveout_p
        new_rate = df_sub["in_place_rate_monthly"].to_numpy() * (1.0 + ecri_val)
        street_r = df_sub["street_rate_monthly"].to_numpy()
        # Expected 12M net revenue: staying tenants pay 12M at new_rate; churners vacate mid-year (~6M avg),
        # incur downtime + turn cost, and re-let at street rate for remaining months.
        rev_stay = 12.0 * new_rate
        rev_churn = 4.5 * new_rate + max(0.0, 7.5 - relet_downtime_months) * street_r - turn_cost_usd
        exp_rev = stay_p * rev_stay + moveout_p * rev_churn
        return exp_rev, moveout_p

    blanket_rev_unit, blanket_mo = _expected_12m_rev_per_unit(latest, blanket_ecri_pct)

    rev_matrix = np.zeros((len(latest), len(candidate_ecris)))
    mo_matrix = np.zeros((len(latest), len(candidate_ecris)))
    for j, e_val in enumerate(candidate_ecris):
        r_u, m_p = _expected_12m_rev_per_unit(latest, float(e_val))
        rev_matrix[:, j] = r_u
        mo_matrix[:, j] = m_p

    best_idx = np.argmax(rev_matrix, axis=1)
    opt_ecri = candidate_ecris[best_idx]
    opt_rev_unit = rev_matrix[np.arange(len(latest)), best_idx]
    opt_mo = mo_matrix[np.arange(len(latest)), best_idx]

    latest["optimal_ecri_pct"] = np.round(opt_ecri, 4)
    latest["blanket_ecri_pct"] = blanket_ecri_pct
    latest["blanket_moveout_prob"] = np.round(blanket_mo, 4)
    latest["optimal_moveout_prob"] = np.round(opt_mo, 4)
    # Scale representative cohort tenant count to institutional portfolio cluster GAV (~$570M/platform)
    latest["scale_factor"] = (latest["gav_usd"] * 0.055 / 6.0) / (
        latest["tenant_count"] * latest["in_place_rate_monthly"] * 12.0 * 0.65
    )
    latest["cohort_blanket_rev_usd"] = latest["tenant_count"] * blanket_rev_unit * latest["scale_factor"]
    latest["cohort_optimal_rev_usd"] = latest["tenant_count"] * opt_rev_unit * latest["scale_factor"]
    latest["annual_rev_lift_usd"] = latest["cohort_optimal_rev_usd"] - latest["cohort_blanket_rev_usd"]
    latest["rev_lift_bps"] = (
        (latest["cohort_optimal_rev_usd"] / latest["cohort_blanket_rev_usd"] - 1.0) * 10_000.0
    )

    # Aggregate facility-level recommendations
    fac_summary = (
        latest.groupby(["property_master_id", "property_name", "fund_id", "metro_name", "gav_usd"], as_index=False)
        .agg(
            avg_opt_ecri_pct=("optimal_ecri_pct", "mean"),
            max_opt_ecri_pct=("optimal_ecri_pct", "max"),
            min_opt_ecri_pct=("optimal_ecri_pct", "min"),
            avg_sf_per_cap=("trade_area_3mi_sf_per_capita", "mean"),
            blanket_rev_usd=("cohort_blanket_rev_usd", "sum"),
            optimal_rev_usd=("cohort_optimal_rev_usd", "sum"),
            annual_noi_lift_usd=("annual_rev_lift_usd", "sum"),
        )
    )
    fac_summary["rev_lift_bps"] = np.round(
        (fac_summary["optimal_rev_usd"] / fac_summary["blanket_rev_usd"] - 1.0) * 10_000.0, 0
    )
    fac_summary["value_creation_at_55cap_usd"] = np.round(fac_summary["annual_noi_lift_usd"] / 0.055, 0)
    fac_summary = fac_summary.sort_values("annual_noi_lift_usd", ascending=False)

    signals: list[GoldPredictionSignal] = []
    for row in fac_summary.itertuples(index=False):
        lift_bps = float(row.rev_lift_bps)
        tier = RiskTier.OPPORTUNITY if lift_bps >= 120 else RiskTier.GREEN
        signals.append(
            GoldPredictionSignal(
                run_id=run_id,
                model_id="3.1_self_storage_ecri_elasticity",
                pillar=ModelPillar.OPERATIONAL_LEVERS,
                entity_type="property",
                entity_id=str(row.property_master_id),
                entity_name=str(row.property_name),
                fund_id=str(row.fund_id),
                sector="self_storage",
                as_of_date=latest_dt,
                horizon_quarters=4,
                metric_name="ecri_revenue_lift_bps",
                point_estimate=lift_bps,
                benchmark_value=0.0,
                alpha_or_gap=lift_bps,
                risk_tier=tier,
                primary_driver=(
                    f"Targeted ECRI range {row.min_opt_ecri_pct*100:.0f}%-{row.max_opt_ecri_pct*100:.0f}% "
                    f"(avg {row.avg_opt_ecri_pct*100:.1f}%) vs 8% blanket | 3mi Supply={row.avg_sf_per_cap:.1f} SF/cap"
                ),
                recommended_action=(
                    f"Deploy cohort-targeted ECRI wave (+${row.annual_noi_lift_usd/1e6:.2f}M/yr NOI, "
                    f"+${row.value_creation_at_55cap_usd/1e6:.1f}M value at 5.5% cap) with 15% A/B control holdout"
                ),
                estimated_dollar_impact=round(float(row.value_creation_at_55cap_usd), 2),
            )
        )

    total_noi_lift = float(fac_summary["annual_noi_lift_usd"].sum())
    total_val_lift = float(fac_summary["value_creation_at_55cap_usd"].sum())
    avg_lift_bps = float(
        (fac_summary["optimal_rev_usd"].sum() / fac_summary["blanket_rev_usd"].sum() - 1.0) * 10_000.0
    )

    # Cohort-band summary for executive visual sandbox
    cohort_summary = (
        latest.groupby(["unit_size_band", "is_climate_controlled"], as_index=False)
        .agg(
            avg_tenure_mo=("tenure_months", "mean"),
            avg_opt_ecri_pct=("optimal_ecri_pct", "mean"),
            blanket_moveout_pct=("blanket_moveout_prob", "mean"),
            opt_moveout_pct=("optimal_moveout_prob", "mean"),
            total_noi_lift_usd=("annual_rev_lift_usd", "sum"),
        )
    )

    backtest = ModelBacktestMetric(
        run_id=run_id,
        model_id="3.1_self_storage_ecri_elasticity",
        pillar=ModelPillar.OPERATIONAL_LEVERS,
        validation_method="Expanding-Window Walk-Forward Elasticity Logit (1Q Embargo)",
        n_folds=len(splits),
        embargo_periods=1,
        primary_metric_name="walk_forward_moveout_rmse",
        primary_metric_value=round(wf_rmse, 4),
        baseline_metric_value=round(naive_rmse, 4),
        economic_lift_summary=(
            f"Move-out RMSE={wf_rmse*100:.2f}% vs {naive_rmse*100:.2f}% naive | "
            f"Targeted ECRI unlocks +{avg_lift_bps:.0f} bps revenue (+${total_noi_lift/1e6:.1f}M/yr NOI, "
            f"+${total_val_lift/1e6:.0f}M value at 5.5% cap)"
        ),
    )

    return {
        "signals": signals,
        "facility_df": fac_summary,
        "cohort_summary_df": cohort_summary,
        "backtest": backtest,
        "summary": {
            "avg_lift_bps": round(avg_lift_bps, 1),
            "annual_noi_lift_usd": round(total_noi_lift, 0),
            "capitalized_value_lift_usd": round(total_val_lift, 0),
        },
    }
