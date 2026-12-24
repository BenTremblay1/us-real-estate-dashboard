"""Model 1.2 — Senior Living Operator, Staffing & Regulatory Distress Early Warning.

Uses an expanding-window walk-forward Discrete-Time Hazard classifier (regularized
logistic hazard with strict 2-quarter embargo gap) to predict EBITDAR coverage falling
below 1.15x TWO QUARTERS AHEAD from leading CMS/operational precursors:
  - Agency/contract nursing % of payroll & QoQ jump
  - CMS 12-month health deficiency citations & overall star rating
  - Annualized RN turnover & local BLS RN wage inflation
  - Census occupancy momentum
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from pere_analytics.quant.validation import walk_forward_splits
from pere_analytics.schemas.contracts import (
    GoldPredictionSignal,
    ModelBacktestMetric,
    ModelPillar,
    RiskTier,
)

FEATURE_COLS = [
    "agency_labor_pct_of_payroll",
    "agency_labor_qoq_chg",
    "rn_turnover_annualized",
    "cms_deficiency_count_12m",
    "cms_overall_star_rating",
    "local_rn_wage_yoy_pct",
    "census_occupancy",
    "occupancy_qoq_chg",
    "ebitdar_coverage_ratio",
]


def run_senior_living_distress_radar(
    staged_dir: Path | str = "data/02_staged/synthetic",
    run_id: str = "run_latest",
    horizon_quarters: int = 2,
    breach_threshold: float = 1.15,
) -> dict[str, Any]:
    """Train walk-forward 2Q-ahead operator distress hazard model and score live facilities."""
    base = Path(staged_dir)
    sl = pd.read_parquet(base / "senior_living_metrics.parquet")
    props = pd.read_parquet(base / "properties.parquet")

    sl = sl.sort_values(["property_master_id", "period_end_date"]).copy()
    sl["period_end_date"] = pd.to_datetime(sl["period_end_date"]).dt.date

    # Point-in-time momentum features (strictly backward-looking)
    grp = sl.groupby("property_master_id")
    sl["agency_labor_qoq_chg"] = grp["agency_labor_pct_of_payroll"].diff().fillna(0.0)
    sl["occupancy_qoq_chg"] = grp["census_occupancy"].diff().fillna(0.0)

    # Forward target: EBITDAR coverage breach (<1.15x) 2 quarters ahead
    sl["fwd_coverage"] = grp["ebitdar_coverage_ratio"].shift(-horizon_quarters)
    sl["target_breach_2q"] = (sl["fwd_coverage"] < breach_threshold).astype(float)

    train_panel = sl.dropna(subset=["fwd_coverage"] + FEATURE_COLS).copy()
    ordered_dates = sorted(train_panel["period_end_date"].unique())

    # Expanding-window walk-forward validation with embargo == horizon_quarters (zero leakage!)
    splits = walk_forward_splits(
        ordered_periods=ordered_dates,
        min_train_periods=10,
        test_window=3,
        embargo_periods=horizon_quarters,
    )

    oof_y: list[float] = []
    oof_pred: list[float] = []
    oof_naive: list[float] = []

    for sp in splits:
        tr = train_panel[train_panel["period_end_date"].isin(sp.train_periods)]
        te = train_panel[train_panel["period_end_date"].isin(sp.test_periods)]
        if tr["target_breach_2q"].nunique() < 2 or len(te) == 0:
            continue
        pipe = Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=500)),
            ]
        )
        pipe.fit(tr[FEATURE_COLS], tr["target_breach_2q"].astype(int))
        probs = pipe.predict_proba(te[FEATURE_COLS])[:, 1]
        # Naive baseline: just invert current EBITDAR coverage (lagging indicator!)
        naive_score = -te["ebitdar_coverage_ratio"].to_numpy()
        oof_y.extend(te["target_breach_2q"].tolist())
        oof_pred.extend(probs.tolist())
        oof_naive.extend(naive_score.tolist())

    wf_auc = float(roc_auc_score(oof_y, oof_pred)) if len(set(oof_y)) > 1 else 0.5
    naive_auc = float(roc_auc_score(oof_y, oof_naive)) if len(set(oof_y)) > 1 else 0.5

    # Refit final production model on all labeled point-in-time history
    final_pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=500)),
        ]
    )
    final_pipe.fit(train_panel[FEATURE_COLS], train_panel["target_breach_2q"].astype(int))

    # Extract standardized coefficients for plain-English explainability
    coefs = dict(zip(FEATURE_COLS, final_pipe.named_steps["clf"].coef_[0]))

    # Score latest snapshot for every Senior Living facility
    latest_dt = sl["period_end_date"].max()
    latest = (
        sl[sl["period_end_date"] == latest_dt]
        .merge(
            props[["property_master_id", "property_name", "fund_id", "sector", "metro_name", "gav_usd"]],
            on="property_master_id",
            how="left",
        )
        .copy()
    )
    latest["distress_prob_2q"] = final_pipe.predict_proba(latest[FEATURE_COLS])[:, 1]
    latest = latest.sort_values("distress_prob_2q", ascending=False)

    signals: list[GoldPredictionSignal] = []
    detail_rows: list[dict[str, Any]] = []

    for row in latest.itertuples(index=False):
        prob = float(row.distress_prob_2q)
        # Value at risk: ~15% valuation impairment if operator enters EBITDAR distress spiral
        val_at_risk = float(row.gav_usd) * 0.15 * prob
        if prob >= 0.55:
            tier = RiskTier.RED
            action = (
                "Deploy clinical/operations turnaround audit immediately; review JV management "
                "termination triggers and replace agency nurse staffing"
            )
        elif prob >= 0.28:
            tier = RiskTier.AMBER
            action = (
                "Place operator on monthly staffing & CMS deficiency watch; verify local RN "
                "retention plan and care-fee billing"
            )
        else:
            tier = RiskTier.GREEN
            action = "Healthy staffing & CMS profile; benchmark best practices across JV peers"

        driver = (
            f"Agency labor={row.agency_labor_pct_of_payroll*100:.1f}%, "
            f"CMS Deficiencies={int(row.cms_deficiency_count_12m)}, "
            f"RN Turnover={row.rn_turnover_annualized*100:.0f}%, "
            f"Current Coverage={row.ebitdar_coverage_ratio:.2f}x"
        )

        detail_rows.append(
            {
                "property_master_id": row.property_master_id,
                "property_name": row.property_name,
                "operator_id": row.operator_id,
                "operator_name": row.operator_name,
                "sector": row.sector,
                "metro_name": row.metro_name,
                "gav_usd": float(row.gav_usd),
                "distress_prob_2q": round(prob, 4),
                "current_coverage": float(row.ebitdar_coverage_ratio),
                "agency_labor_pct": float(row.agency_labor_pct_of_payroll),
                "rn_turnover_pct": float(row.rn_turnover_annualized),
                "cms_stars": int(row.cms_overall_star_rating),
                "cms_deficiencies": int(row.cms_deficiency_count_12m),
                "census_occupancy": float(row.census_occupancy),
                "value_at_risk_usd": round(val_at_risk, 0),
                "risk_tier": tier.value,
            }
        )

        signals.append(
            GoldPredictionSignal(
                run_id=run_id,
                model_id="1.2_senior_living_operator_distress",
                pillar=ModelPillar.LANDMINE_RADAR,
                entity_type="property",
                entity_id=str(row.property_master_id),
                entity_name=str(row.property_name),
                fund_id=str(row.fund_id),
                sector=str(row.sector),
                as_of_date=latest_dt,
                horizon_quarters=horizon_quarters,
                metric_name="prob_ebitdar_breach_2q",
                point_estimate=round(prob, 4),
                lower_bound_p10=round(max(0.0, prob - 0.12), 4),
                upper_bound_p90=round(min(1.0, prob + 0.12), 4),
                benchmark_value=0.20,
                alpha_or_gap=round(prob - 0.20, 4),
                risk_tier=tier,
                primary_driver=driver,
                recommended_action=action,
                estimated_dollar_impact=round(val_at_risk, 2),
            )
        )

    detail_df = pd.DataFrame(detail_rows)
    op_summary = (
        detail_df.groupby(["operator_id", "operator_name"], as_index=False)
        .agg(
            facilities=("property_master_id", "count"),
            avg_distress_prob=("distress_prob_2q", "mean"),
            avg_agency_pct=("agency_labor_pct", "mean"),
            avg_coverage=("current_coverage", "mean"),
            avg_cms_stars=("cms_stars", "mean"),
            total_var_usd=("value_at_risk_usd", "sum"),
        )
        .sort_values("avg_distress_prob", ascending=False)
    )

    backtest = ModelBacktestMetric(
        run_id=run_id,
        model_id="1.2_senior_living_operator_distress",
        pillar=ModelPillar.LANDMINE_RADAR,
        validation_method="Expanding-Window Walk-Forward CV (2Q Embargo)",
        n_folds=len(splits),
        embargo_periods=horizon_quarters,
        primary_metric_name="walk_forward_roc_auc",
        primary_metric_value=round(wf_auc, 4),
        baseline_metric_value=round(naive_auc, 4),
        economic_lift_summary=(
            f"Out-of-time AUC={wf_auc:.3f} vs {naive_auc:.3f} lagging coverage baseline "
            f"(+{(wf_auc - naive_auc)*100:.1f} pts early-warning lift across {len(splits)} folds)"
        ),
    )

    return {
        "signals": signals,
        "detail_df": detail_df,
        "operator_summary_df": op_summary,
        "feature_weights": {k: round(float(v), 3) for k, v in coefs.items()},
        "backtest": backtest,
    }
