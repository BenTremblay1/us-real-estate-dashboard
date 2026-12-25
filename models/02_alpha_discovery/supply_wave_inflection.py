"""Model 2.1 — Submarket Supply-Wave & Effective Rent Inflection Nowcaster (v2).

Institutional production quant stack:
  1. Stacked Ensemble (Ridge Linear Panel + LightGBM Regressor) predicting forward 4Q
     Net Effective Rent Growth from under-construction overhang, permit collapses,
     BLS QCEW job velocity, and CompStak concessions.
  2. Dual Leakage-Proof Validation:
     - Temporal Expanding-Window Walk-Forward CV with 4-quarter embargo gap
     - Spatial Block Leave-Metro-Group-Out CV (``spatial_block_splits``) testing unseen MSAs!
  3. Exact ``shap.TreeExplainer`` global & submarket-level feature attributions.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import lightgbm as lgb
import numpy as np
import pandas as pd
import shap
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import Ridge
from sklearn.metrics import root_mean_squared_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from pere_analytics.quant.validation import spatial_block_splits, walk_forward_splits
from pere_analytics.schemas.contracts import (
    GoldPredictionSignal,
    ModelBacktestMetric,
    ModelPillar,
    RiskTier,
)

NUM_FEATURES = [
    "under_construction_pct",
    "deliveries_pct_4q",
    "permits_yoy_pct",
    "permits_yoy_lag2",
    "qcew_sector_job_growth_yoy",
    "concession_months",
    "vacancy_rate",
    "effective_rent_growth_yoy",
    "senior_pop_75plus_cagr",
    "housing_mobility_index",
]

FEATURE_LABELS: dict[str, str] = {
    "under_construction_pct": "Under-Construction % Stock",
    "deliveries_pct_4q": "4Q Deliveries Overhang",
    "permits_yoy_pct": "Permits YoY Inflection",
    "permits_yoy_lag2": "Lagged Permits (2Q)",
    "qcew_sector_job_growth_yoy": "BLS QCEW Sector Jobs YoY",
    "concession_months": "CompStak Free-Rent Months",
    "vacancy_rate": "Submarket Vacancy",
    "effective_rent_growth_yoy": "Trailing Effective Rent",
    "senior_pop_75plus_cagr": "Census 75+ Senior CAGR",
    "housing_mobility_index": "Housing Mobility Index",
}


def _make_ridge_pipeline() -> Pipeline:
    pre = ColumnTransformer(
        [
            ("num", StandardScaler(), NUM_FEATURES),
            ("cat", OneHotEncoder(handle_unknown="ignore"), ["sector"]),
        ]
    )
    return Pipeline([("pre", pre), ("reg", Ridge(alpha=8.0))])


def _make_lgb_design(df: pd.DataFrame, sector_cats: list[str]) -> pd.DataFrame:
    out = df[NUM_FEATURES].copy()
    for s in sector_cats:
        out[f"sec_{s}"] = (df["sector"] == s).astype(float)
    return out


def _fit_lgb_reg(X: pd.DataFrame, y: pd.Series) -> lgb.LGBMRegressor:
    reg = lgb.LGBMRegressor(
        n_estimators=75,
        learning_rate=0.05,
        num_leaves=12,
        min_child_samples=15,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=42,
        verbose=-1,
    )
    reg.fit(X, y)
    return reg


def run_supply_wave_nowcaster(
    staged_dir: Path | str = "data/02_staged/synthetic",
    run_id: str = "run_latest",
    horizon_quarters: int = 4,
) -> dict[str, Any]:
    """Train dual-validated Ridge+LightGBM submarket rent nowcaster with SHAP explanations."""
    base = Path(staged_dir)
    sm = pd.read_parquet(base / "vendor_submarkets.parquet")
    sm["period_end_date"] = pd.to_datetime(sm["period_end_date"]).dt.date
    sm = sm.sort_values(["submarket_id", "period_end_date"]).copy()

    grp = sm.groupby("submarket_id")
    sm["permits_yoy_lag2"] = grp["permits_yoy_pct"].shift(2)
    sm["fwd_eff_rent_growth"] = grp["effective_rent_growth_yoy"].shift(-horizon_quarters)

    train_panel = sm.dropna(subset=NUM_FEATURES + ["fwd_eff_rent_growth"]).copy()
    sector_cats = sorted(train_panel["sector"].unique().tolist())
    ordered_dates = sorted(train_panel["period_end_date"].unique())

    # 1. Temporal Expanding-Window Walk-Forward CV (4Q Embargo)
    splits = walk_forward_splits(
        ordered_periods=ordered_dates,
        min_train_periods=10,
        test_window=3,
        embargo_periods=horizon_quarters,
    )

    oof_true: list[float] = []
    oof_pred: list[float] = []
    oof_naive: list[float] = []

    for sp in splits:
        tr = train_panel[train_panel["period_end_date"].isin(sp.train_periods)]
        te = train_panel[train_panel["period_end_date"].isin(sp.test_periods)]
        if len(tr) < 40 or len(te) == 0:
            continue
        r_pipe = _make_ridge_pipeline().fit(tr[NUM_FEATURES + ["sector"]], tr["fwd_eff_rent_growth"])
        l_reg = _fit_lgb_reg(_make_lgb_design(tr, sector_cats), tr["fwd_eff_rent_growth"])
        preds = 0.65 * r_pipe.predict(te[NUM_FEATURES + ["sector"]]) + 0.35 * l_reg.predict(
            _make_lgb_design(te, sector_cats)
        )
        oof_true.extend(te["fwd_eff_rent_growth"].tolist())
        oof_pred.extend(preds.tolist())
        oof_naive.extend(te["effective_rent_growth_yoy"].tolist())

    wf_rmse = float(root_mean_squared_error(oof_true, oof_pred))
    naive_rmse = float(root_mean_squared_error(oof_true, oof_naive))
    resid_std = float(np.std(np.array(oof_true) - np.array(oof_pred)))

    # 2. Spatial Block Leave-Metro-Group-Out CV (verifies unseen-MSA generalization!)
    sp_splits = spatial_block_splits(sorted(train_panel["cbsa_code"].unique()), n_folds=4)
    sp_true: list[float] = []
    sp_pred: list[float] = []
    for sp in sp_splits:
        tr = train_panel[train_panel["cbsa_code"].isin(sp.train_groups)]
        te = train_panel[train_panel["cbsa_code"].isin(sp.test_groups)]
        r_pipe = _make_ridge_pipeline().fit(tr[NUM_FEATURES + ["sector"]], tr["fwd_eff_rent_growth"])
        l_reg = _fit_lgb_reg(_make_lgb_design(tr, sector_cats), tr["fwd_eff_rent_growth"])
        preds = 0.65 * r_pipe.predict(te[NUM_FEATURES + ["sector"]]) + 0.35 * l_reg.predict(
            _make_lgb_design(te, sector_cats)
        )
        sp_true.extend(te["fwd_eff_rent_growth"].tolist())
        sp_pred.extend(preds.tolist())
    spatial_rmse = float(root_mean_squared_error(sp_true, sp_pred))

    # Fit final ensemble on all labeled point-in-time history
    final_ridge = _make_ridge_pipeline().fit(
        train_panel[NUM_FEATURES + ["sector"]], train_panel["fwd_eff_rent_growth"]
    )
    final_lgb = _fit_lgb_reg(
        _make_lgb_design(train_panel, sector_cats), train_panel["fwd_eff_rent_growth"]
    )

    latest_dt = sm["period_end_date"].max()
    latest = sm[sm["period_end_date"] == latest_dt].dropna(subset=NUM_FEATURES).reset_index(drop=True)
    X_lat_lgb = _make_lgb_design(latest, sector_cats)

    latest["pred_fwd_4q_rent"] = 0.65 * final_ridge.predict(
        latest[NUM_FEATURES + ["sector"]]
    ) + 0.35 * final_lgb.predict(X_lat_lgb)
    latest["inflection_delta"] = latest["pred_fwd_4q_rent"] - latest["effective_rent_growth_yoy"]

    # SHAP global & submarket explanations on LightGBM branch
    explainer = shap.TreeExplainer(final_lgb)
    shap_vals = np.asarray(explainer.shap_values(X_lat_lgb))
    global_shap = [
        {
            "feature": f,
            "label": FEATURE_LABELS.get(f, f),
            "mean_abs_shap_bps": round(float(np.mean(np.abs(shap_vals[:, i])) * 10_000.0), 1),
        }
        for i, f in enumerate(NUM_FEATURES)
    ]
    global_shap.sort(key=lambda d: d["mean_abs_shap_bps"], reverse=True)

    sub_shap_txt: list[str] = []
    for r_i in range(len(latest)):
        num_shaps = shap_vals[r_i, : len(NUM_FEATURES)]
        top_j = np.argsort(np.abs(num_shaps))[::-1][:2]
        sub_shap_txt.append(
            " | ".join(
                f"{FEATURE_LABELS.get(NUM_FEATURES[j], NUM_FEATURES[j])} ({num_shaps[j]*10_000:+.0f}bps)"
                for j in top_j
            )
        )
    latest["top_shap_driver"] = sub_shap_txt
    latest = latest.sort_values("pred_fwd_4q_rent", ascending=False)

    signals: list[GoldPredictionSignal] = []
    detail_rows: list[dict[str, Any]] = []

    for row in latest.itertuples(index=False):
        fwd = float(row.pred_fwd_4q_rent)
        trail = float(row.effective_rent_growth_yoy)
        delta = float(row.inflection_delta)
        uc = float(row.under_construction_pct)
        perm = float(row.permits_yoy_pct)

        if delta >= 0.010 and fwd >= 0.025:
            phase = "Trough Inflection (Buy Ahead)"
            tier = RiskTier.OPPORTUNITY
            action = "Accelerate acquisitions 2-4Q ahead of NCREIF consensus while permits sit at trough"
        elif fwd >= 0.032:
            phase = "Expansion / Outperform"
            tier = RiskTier.OPPORTUNITY
            action = "Overweight core-plus & value-add deployment; push renewal rent spreads"
        elif fwd <= 0.002 or (uc >= 0.055 and delta < -0.005):
            phase = "Supply Overhang / Avoid"
            tier = RiskTier.RED
            action = "Pause acquisitions, defend occupancy with targeted concessions, or recycle non-core assets"
        elif fwd < 0.020:
            phase = "Digesting Supply (Watch)"
            tier = RiskTier.AMBER
            action = "Hold dry powder until under-construction pipeline drops below 3.5% of stock"
        else:
            phase = "Balanced Growth"
            tier = RiskTier.GREEN
            action = "Maintain strategic benchmark weight; prioritize operational execution"

        est_impact = abs(fwd - 0.020) * 500_000_000.0
        detail_rows.append(
            {
                "submarket_id": row.submarket_id,
                "cbsa_code": row.cbsa_code,
                "metro_name": row.metro_name,
                "submarket_name": row.submarket_name,
                "sector": row.sector,
                "under_construction_pct": round(uc, 4),
                "permits_yoy_pct": round(perm, 4),
                "qcew_job_growth_yoy": round(float(row.qcew_sector_job_growth_yoy), 4),
                "concession_months": float(row.concession_months),
                "vacancy_rate": float(row.vacancy_rate),
                "trailing_eff_rent_yoy": round(trail, 4),
                "pred_fwd_4q_rent_yoy": round(fwd, 4),
                "inflection_delta_bps": round(delta * 10_000.0, 0),
                "top_shap_driver": row.top_shap_driver,
                "supply_clock_phase": phase,
                "risk_tier": tier.value,
            }
        )

        signals.append(
            GoldPredictionSignal(
                run_id=run_id,
                model_id="2.1_supply_wave_rent_inflection",
                pillar=ModelPillar.ALPHA_DISCOVERY,
                entity_type="submarket",
                entity_id=str(row.submarket_id),
                entity_name=f"{row.submarket_name} ({row.sector})",
                sector=str(row.sector),
                as_of_date=latest_dt,
                horizon_quarters=horizon_quarters,
                metric_name="pred_fwd_4q_effective_rent_growth",
                point_estimate=round(fwd, 4),
                lower_bound_p10=round(fwd - 1.28 * resid_std, 4),
                upper_bound_p90=round(fwd + 1.28 * resid_std, 4),
                benchmark_value=round(trail, 4),
                alpha_or_gap=round(delta, 4),
                risk_tier=tier,
                primary_driver=f"{phase} | SHAP: {row.top_shap_driver}",
                recommended_action=action,
                estimated_dollar_impact=round(est_impact, 2),
            )
        )

    detail_df = pd.DataFrame(detail_rows)
    backtest = ModelBacktestMetric(
        run_id=run_id,
        model_id="2.1_supply_wave_rent_inflection",
        pillar=ModelPillar.ALPHA_DISCOVERY,
        validation_method="Dual Temporal Walk-Forward (4Q Embargo) + Spatial Block MSA CV + SHAP",
        n_folds=len(splits),
        embargo_periods=horizon_quarters,
        primary_metric_name="walk_forward_rmse_rent_growth",
        primary_metric_value=round(wf_rmse, 4),
        baseline_metric_value=round(naive_rmse, 4),
        economic_lift_summary=(
            f"Temporal RMSE={wf_rmse*100:.2f}% vs {naive_rmse*100:.2f}% naive "
            f"({(1 - wf_rmse/naive_rmse)*100:.1f}% better) | Unseen-MSA Spatial RMSE={spatial_rmse*100:.2f}%"
        ),
    )

    return {
        "signals": signals,
        "detail_df": detail_df,
        "global_shap": global_shap,
        "spatial_rmse": round(spatial_rmse, 4),
        "backtest": backtest,
    }
