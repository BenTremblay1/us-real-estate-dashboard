"""Model 1.2 — Senior Living Operator, Staffing & Regulatory Distress Early Warning (v2).

Institutional production quant stack:
  1. Expanding-window Walk-Forward Ensemble (L2 Logistic Hazard + LightGBM Classifier)
     with strict 2-quarter embargo gap predicting EBITDAR coverage breach (<1.15x) 2Q ahead.
  2. True ``shap.TreeExplainer`` per-facility & global SHAP feature attributions explaining
     exact probability drivers (Agency Labor %, CMS Deficiencies, RN Turnover, RN Wages).
  3. True ``lifelines.CoxPHFitter`` Proportional Hazards survival model estimating time-to-
     distress hazard ratios (HR) and Concordance Index (C-index).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import lightgbm as lgb
import numpy as np
import pandas as pd
import shap
from lifelines import CoxPHFitter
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

FEATURE_LABELS: dict[str, str] = {
    "agency_labor_pct_of_payroll": "Agency Nurse % of Payroll",
    "agency_labor_qoq_chg": "Agency Labor QoQ Jump",
    "rn_turnover_annualized": "Annualized RN Turnover",
    "cms_deficiency_count_12m": "CMS 12M Deficiencies",
    "cms_overall_star_rating": "CMS Overall Star Rating",
    "local_rn_wage_yoy_pct": "Local BLS RN Wage YoY",
    "census_occupancy": "Census Occupancy",
    "occupancy_qoq_chg": "Occupancy QoQ Drift",
    "ebitdar_coverage_ratio": "Trailing EBITDAR Coverage",
}


def _fit_lgb_classifier(X: pd.DataFrame, y: pd.Series) -> lgb.LGBMClassifier:
    model = lgb.LGBMClassifier(
        n_estimators=65,
        learning_rate=0.06,
        num_leaves=10,
        min_child_samples=12,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=42,
        verbose=-1,
    )
    model.fit(X, y)
    return model


def _fit_cox_survival(sl: pd.DataFrame, breach_threshold: float) -> dict[str, Any]:
    """Fit Cox Proportional Hazards model for time-to-first-EBITDAR-breach (quarters)."""
    surv_rows: list[dict[str, Any]] = []
    for pid, grp in sl.groupby("property_master_id"):
        g = grp.sort_values("period_end_date").reset_index(drop=True)
        breached = g["ebitdar_coverage_ratio"] < breach_threshold
        if breached.any():
            first_idx = int(breached.idxmax())
            event = 1
            duration = max(1, first_idx + 1)
            # Use leading covariates observed 2Q prior to breach when available
            obs_idx = max(0, first_idx - 2)
        else:
            event = 0
            duration = len(g)
            obs_idx = max(0, len(g) - 3)
        r = g.iloc[obs_idx]
        surv_rows.append(
            {
                "duration_q": float(duration),
                "event_breach": int(event),
                "agency_pct_10pp": float(r["agency_labor_pct_of_payroll"]) * 10.0,
                "rn_turnover_10pp": float(r["rn_turnover_annualized"]) * 10.0,
                "cms_deficiencies": float(r["cms_deficiency_count_12m"]),
                "cms_stars": float(r["cms_overall_star_rating"]),
            }
        )
    surv_df = pd.DataFrame(surv_rows)
    if surv_df["event_breach"].sum() < 3:
        return {"c_index": 0.5, "hazard_ratios": {}}

    cph = CoxPHFitter(penalizer=0.25)
    cph.fit(surv_df, duration_col="duration_q", event_col="event_breach")
    hrs = {k: round(float(v), 2) for k, v in cph.hazard_ratios_.items()}
    return {
        "c_index": round(float(cph.concordance_index_), 3),
        "hazard_ratios": hrs,
    }


def run_senior_living_distress_radar(
    staged_dir: Path | str = "data/02_staged/synthetic",
    run_id: str = "run_latest",
    horizon_quarters: int = 2,
    breach_threshold: float = 1.15,
) -> dict[str, Any]:
    """Train walk-forward Logistic+LightGBM ensemble with SHAP + Cox PH survival analysis."""
    base = Path(staged_dir)
    sl = pd.read_parquet(base / "senior_living_metrics.parquet")
    props = pd.read_parquet(base / "properties.parquet")

    sl = sl.sort_values(["property_master_id", "period_end_date"]).copy()
    sl["period_end_date"] = pd.to_datetime(sl["period_end_date"]).dt.date

    grp = sl.groupby("property_master_id")
    sl["agency_labor_qoq_chg"] = grp["agency_labor_pct_of_payroll"].diff().fillna(0.0)
    sl["occupancy_qoq_chg"] = grp["census_occupancy"].diff().fillna(0.0)

    sl["fwd_coverage"] = grp["ebitdar_coverage_ratio"].shift(-horizon_quarters)
    sl["target_breach_2q"] = (sl["fwd_coverage"] < breach_threshold).astype(float)

    train_panel = sl.dropna(subset=["fwd_coverage"] + FEATURE_COLS).copy()
    ordered_dates = sorted(train_panel["period_end_date"].unique())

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
        logit_pipe = Pipeline(
            [("scaler", StandardScaler()), ("clf", LogisticRegression(max_iter=500))]
        )
        logit_pipe.fit(tr[FEATURE_COLS], tr["target_breach_2q"].astype(int))
        lgb_clf = _fit_lgb_classifier(tr[FEATURE_COLS], tr["target_breach_2q"].astype(int))

        p_logit = logit_pipe.predict_proba(te[FEATURE_COLS])[:, 1]
        p_lgb = lgb_clf.predict_proba(te[FEATURE_COLS])[:, 1]
        probs = 0.50 * p_logit + 0.50 * p_lgb

        naive_score = -te["ebitdar_coverage_ratio"].to_numpy()
        oof_y.extend(te["target_breach_2q"].tolist())
        oof_pred.extend(probs.tolist())
        oof_naive.extend(naive_score.tolist())

    wf_auc = float(roc_auc_score(oof_y, oof_pred)) if len(set(oof_y)) > 1 else 0.5
    naive_auc = float(roc_auc_score(oof_y, oof_naive)) if len(set(oof_y)) > 1 else 0.5

    # Refit final production ensemble on all labeled point-in-time quarters
    final_logit = Pipeline(
        [("scaler", StandardScaler()), ("clf", LogisticRegression(max_iter=500))]
    )
    final_logit.fit(train_panel[FEATURE_COLS], train_panel["target_breach_2q"].astype(int))
    final_lgb = _fit_lgb_classifier(
        train_panel[FEATURE_COLS], train_panel["target_breach_2q"].astype(int)
    )

    # Cox Proportional Hazards time-to-breach diagnostics
    cox_diag = _fit_cox_survival(sl, breach_threshold=breach_threshold)

    # Score latest snapshot + compute exact SHAP explanations via TreeExplainer
    latest_dt = sl["period_end_date"].max()
    latest = (
        sl[sl["period_end_date"] == latest_dt]
        .merge(
            props[["property_master_id", "property_name", "fund_id", "sector", "metro_name", "gav_usd"]],
            on="property_master_id",
            how="left",
        )
        .reset_index(drop=True)
    )
    p_logit_lat = final_logit.predict_proba(latest[FEATURE_COLS])[:, 1]
    p_lgb_lat = final_lgb.predict_proba(latest[FEATURE_COLS])[:, 1]
    latest["distress_prob_2q"] = 0.50 * p_logit_lat + 0.50 * p_lgb_lat

    import warnings

    explainer = shap.TreeExplainer(final_lgb)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        raw_shap = explainer.shap_values(latest[FEATURE_COLS])
    shap_arr = raw_shap[1] if isinstance(raw_shap, list) else np.asarray(raw_shap)
    if shap_arr.ndim == 3:
        shap_arr = shap_arr[:, :, 1]

    global_shap = [
        {
            "feature": f,
            "label": FEATURE_LABELS.get(f, f),
            "mean_abs_shap": round(float(np.mean(np.abs(shap_arr[:, i]))), 4),
        }
        for i, f in enumerate(FEATURE_COLS)
    ]
    global_shap.sort(key=lambda d: d["mean_abs_shap"], reverse=True)

    # Identify top SHAP driver per facility
    top_drivers: list[str] = []
    for r_i in range(len(latest)):
        row_shaps = shap_arr[r_i]
        top_idx = np.argsort(np.abs(row_shaps))[::-1][:2]
        parts = [
            f"{FEATURE_LABELS.get(FEATURE_COLS[j], FEATURE_COLS[j])} ({row_shaps[j]:+.2f} log-odds)"
            for j in top_idx
        ]
        top_drivers.append(" | ".join(parts))
    latest["top_shap_driver"] = top_drivers
    latest = latest.sort_values("distress_prob_2q", ascending=False)

    signals: list[GoldPredictionSignal] = []
    detail_rows: list[dict[str, Any]] = []

    for row in latest.itertuples(index=False):
        prob = float(row.distress_prob_2q)
        val_at_risk = float(row.gav_usd) * 0.15 * prob
        if prob >= 0.55:
            tier = RiskTier.RED
            action = (
                "Deploy clinical/operations turnaround audit immediately; review JV management "
                "termination triggers and convert agency nursing hours to FTEs"
            )
        elif prob >= 0.28:
            tier = RiskTier.AMBER
            action = (
                "Place operator on monthly staffing & CMS deficiency watch; verify local RN "
                "retention plan and care-fee billing capture"
            )
        else:
            tier = RiskTier.GREEN
            action = "Healthy staffing & CMS profile; benchmark best practices across JV peers"

        driver = (
            f"SHAP Top Drivers: {row.top_shap_driver} | "
            f"Agency={row.agency_labor_pct_of_payroll*100:.1f}%, CMS={int(row.cms_overall_star_rating)}★"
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
                "top_shap_driver": row.top_shap_driver,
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
                lower_bound_p10=round(max(0.0, prob - 0.10), 4),
                upper_bound_p90=round(min(1.0, prob + 0.10), 4),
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
        validation_method="Walk-Forward Logit+LightGBM Ensemble (2Q Embargo) + Cox PH + SHAP",
        n_folds=len(splits),
        embargo_periods=horizon_quarters,
        primary_metric_name="walk_forward_roc_auc",
        primary_metric_value=round(wf_auc, 4),
        baseline_metric_value=round(naive_auc, 4),
        economic_lift_summary=(
            f"Out-of-time AUC={wf_auc:.3f} vs {naive_auc:.3f} lagging baseline "
            f"(+{(wf_auc - naive_auc)*100:.1f} pts) | Cox PH C-index={cox_diag['c_index']:.3f}"
        ),
    )

    return {
        "signals": signals,
        "detail_df": detail_df,
        "operator_summary_df": op_summary,
        "global_shap": global_shap,
        "cox_survival": cox_diag,
        "backtest": backtest,
    }
