"""Model 2.1 — Submarket Supply-Wave & Effective Rent Inflection Nowcaster (Pillar 2).

Trains an expanding-window walk-forward Distributed-Lag Panel Forecast (4-quarter
embargo gap for 4-quarter forward target) predicting forward Net Effective Rent Growth
from under-construction overhang, permit collapses, BLS QCEW job velocity, and CompStak
concessions—identifying 'Trough Inflection' submarkets 2-4 quarters before NCREIF turns.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import Ridge
from sklearn.metrics import root_mean_squared_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from pere_analytics.quant.validation import walk_forward_splits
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


def _make_pipeline() -> Pipeline:
    pre = ColumnTransformer(
        [
            ("num", StandardScaler(), NUM_FEATURES),
            ("cat", OneHotEncoder(handle_unknown="ignore"), ["sector"]),
        ]
    )
    return Pipeline([("pre", pre), ("reg", Ridge(alpha=8.0))])


def run_supply_wave_nowcaster(
    staged_dir: Path | str = "data/02_staged/synthetic",
    run_id: str = "run_latest",
    horizon_quarters: int = 4,
) -> dict[str, Any]:
    """Train walk-forward submarket rent inflection model and classify Supply Clock phases."""
    base = Path(staged_dir)
    sm = pd.read_parquet(base / "vendor_submarkets.parquet")
    sm["period_end_date"] = pd.to_datetime(sm["period_end_date"]).dt.date
    sm = sm.sort_values(["submarket_id", "period_end_date"]).copy()

    grp = sm.groupby("submarket_id")
    sm["permits_yoy_lag2"] = grp["permits_yoy_pct"].shift(2)
    sm["fwd_eff_rent_growth"] = grp["effective_rent_growth_yoy"].shift(-horizon_quarters)

    train_panel = sm.dropna(subset=NUM_FEATURES + ["fwd_eff_rent_growth"]).copy()
    ordered_dates = sorted(train_panel["period_end_date"].unique())

    # Strict expanding-window CV with embargo = horizon_quarters (zero look-ahead leakage!)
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
        pipe = _make_pipeline()
        pipe.fit(tr[NUM_FEATURES + ["sector"]], tr["fwd_eff_rent_growth"])
        preds = pipe.predict(te[NUM_FEATURES + ["sector"]])
        oof_true.extend(te["fwd_eff_rent_growth"].tolist())
        oof_pred.extend(preds.tolist())
        # Classic CRE mistake: extrapolating trailing effective rent growth!
        oof_naive.extend(te["effective_rent_growth_yoy"].tolist())

    wf_rmse = float(root_mean_squared_error(oof_true, oof_pred))
    naive_rmse = float(root_mean_squared_error(oof_true, oof_naive))
    resid_std = float(np.std(np.array(oof_true) - np.array(oof_pred)))

    # Fit final model on all available labeled point-in-time quarters
    final_pipe = _make_pipeline()
    final_pipe.fit(train_panel[NUM_FEATURES + ["sector"]], train_panel["fwd_eff_rent_growth"])

    latest_dt = sm["period_end_date"].max()
    latest = sm[sm["period_end_date"] == latest_dt].dropna(subset=NUM_FEATURES).copy()
    latest["pred_fwd_4q_rent"] = final_pipe.predict(latest[NUM_FEATURES + ["sector"]])
    latest["inflection_delta"] = latest["pred_fwd_4q_rent"] - latest["effective_rent_growth_yoy"]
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

        # Illustrative alpha value per $500M deployment sleeve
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
                primary_driver=(
                    f"{phase} | UC={uc*100:.1f}%, Permits YoY={perm*100:+.0f}%, "
                    f"Jobs={row.qcew_sector_job_growth_yoy*100:+.1f}%, Inflection={delta*10_000:+.0f}bps"
                ),
                recommended_action=action,
                estimated_dollar_impact=round(est_impact, 2),
            )
        )

    detail_df = pd.DataFrame(detail_rows)
    backtest = ModelBacktestMetric(
        run_id=run_id,
        model_id="2.1_supply_wave_rent_inflection",
        pillar=ModelPillar.ALPHA_DISCOVERY,
        validation_method="Expanding-Window Walk-Forward Panel CV (4Q Embargo)",
        n_folds=len(splits),
        embargo_periods=horizon_quarters,
        primary_metric_name="walk_forward_rmse_rent_growth",
        primary_metric_value=round(wf_rmse, 4),
        baseline_metric_value=round(naive_rmse, 4),
        economic_lift_summary=(
            f"Forward 4Q rent RMSE={wf_rmse*100:.2f}% vs {naive_rmse*100:.2f}% trailing-rent extrapolation "
            f"({(1 - wf_rmse/naive_rmse)*100:.1f}% error reduction across {len(splits)} out-of-time folds)"
        ),
    )

    return {
        "signals": signals,
        "detail_df": detail_df,
        "backtest": backtest,
    }
