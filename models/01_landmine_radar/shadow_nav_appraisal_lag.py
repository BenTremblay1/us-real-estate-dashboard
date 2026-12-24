"""Model 1.5 — Appraisal Lag & Stale Valuation ('Shadow NAV') Nowcaster.

Combines Geltner (1993) appraisal desmoothing with an expanding-window walk-forward
Ridge State-Space Nowcaster anchored on fast-moving clearing signals (Public REIT
implied cap rates, REIT returns, CompStak concession index, 10Y Treasury, and SLOOS
CRE tightening) to estimate unsmoothed Shadow NAV vs. lagged quarterly appraisals.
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

from pere_analytics.quant.desmoothing import geltner_desmooth
from pere_analytics.quant.validation import walk_forward_splits
from pere_analytics.schemas.contracts import (
    GoldPredictionSignal,
    ModelBacktestMetric,
    ModelPillar,
    RiskTier,
)

NOWCAST_FEATURES = [
    "reit_total_return_qtr",
    "reit_total_return_lag1",
    "reit_implied_cap_rate",
    "reit_ssnoi_growth_yoy",
    "compstak_concession_index",
    "treasury_10y_pct",
    "cre_sloos_tightening_net_pct",
]


def run_shadow_nav_nowcaster(
    staged_dir: Path | str = "data/02_staged/synthetic",
    run_id: str = "run_latest",
) -> dict[str, Any]:
    """Desmooth NCREIF sector returns, nowcast clearing returns, and flag stale appraisals."""
    base = Path(staged_dir)
    bench = pd.read_parquet(base / "public_private_benchmarks.parquet")
    props = pd.read_parquet(base / "properties.parquet")
    argus = pd.read_parquet(base / "argus_valuations.parquet")

    bench["period_end_date"] = pd.to_datetime(bench["period_end_date"]).dt.date
    bench = bench.sort_values(["sector", "period_end_date"]).copy()

    desmooth_rows: list[dict[str, Any]] = []
    sector_diag: list[dict[str, Any]] = []

    for sec, grp in bench.groupby("sector"):
        grp = grp.sort_values("period_end_date").reset_index(drop=True)
        res = geltner_desmooth(grp["ncreif_reported_return_qtr"].tolist())
        grp_aligned = grp.iloc[1:].copy()
        grp_aligned["desmoothed_return_qtr"] = res.desmoothed_returns
        grp_aligned["reit_total_return_lag1"] = grp["reit_total_return_qtr"].shift(1).iloc[1:].values
        # Cumulative lagged appraisal index vs cumulative desmoothed clearing index
        cum_rep = np.cumprod(1.0 + grp_aligned["ncreif_reported_return_qtr"].to_numpy())
        cum_true = np.cumprod(1.0 + grp_aligned["desmoothed_return_qtr"].to_numpy())
        grp_aligned["cum_reported_idx"] = cum_rep * 100.0
        grp_aligned["cum_shadow_idx"] = cum_true * 100.0
        grp_aligned["shadow_nav_gap_pct"] = (cum_true / cum_rep) - 1.0
        desmooth_rows.append(grp_aligned)

        sector_diag.append(
            {
                "sector": str(sec),
                "estimated_alpha": round(res.alpha, 3),
                "reported_vol_qtr": round(res.reported_volatility, 4),
                "desmoothed_vol_qtr": round(res.desmoothed_volatility, 4),
                "volatility_multiplier": round(res.volatility_multiplier, 2),
                "latest_reported_ret_qtr": round(float(grp_aligned["ncreif_reported_return_qtr"].iloc[-1]), 4),
                "latest_shadow_ret_qtr": round(float(grp_aligned["desmoothed_return_qtr"].iloc[-1]), 4),
                "latest_shadow_nav_gap_pct": round(float(grp_aligned["shadow_nav_gap_pct"].iloc[-1]), 4),
                "latest_reit_implied_cap": round(float(grp_aligned["reit_implied_cap_rate"].iloc[-1]), 4),
            }
        )

    panel = pd.concat(desmooth_rows, ignore_index=True)
    ordered_dates = sorted(panel["period_end_date"].unique())

    # Walk-forward validation: nowcast current-quarter true desmoothed clearing return from fast signals
    splits = walk_forward_splits(
        ordered_periods=ordered_dates,
        min_train_periods=12,
        test_window=3,
        embargo_periods=1,
    )

    oof_true: list[float] = []
    oof_pred: list[float] = []
    oof_naive: list[float] = []

    for sp in splits:
        tr = panel[panel["period_end_date"].isin(sp.train_periods)]
        te = panel[panel["period_end_date"].isin(sp.test_periods)]
        pipe = Pipeline([("scaler", StandardScaler()), ("reg", Ridge(alpha=5.0))])
        pipe.fit(tr[NOWCAST_FEATURES], tr["desmoothed_return_qtr"])
        preds = pipe.predict(te[NOWCAST_FEATURES])
        oof_true.extend(te["desmoothed_return_qtr"].tolist())
        oof_pred.extend(preds.tolist())
        oof_naive.extend(te["ncreif_reported_return_qtr"].tolist())

    wf_rmse = float(root_mean_squared_error(oof_true, oof_pred))
    naive_rmse = float(root_mean_squared_error(oof_true, oof_naive))

    # Map sector shadow-NAV gaps onto latest property ARGUS appraisals
    latest_dt = pd.to_datetime(argus["period_end_date"]).max().date()
    latest_argus = (
        argus[pd.to_datetime(argus["period_end_date"]).dt.date == latest_dt]
        .merge(
            props[["property_master_id", "property_name", "fund_id", "sector", "metro_name"]],
            on="property_master_id",
            how="left",
        )
    )
    sec_gap_map = {d["sector"]: d["latest_shadow_nav_gap_pct"] for d in sector_diag}
    sec_reit_cap = {d["sector"]: d["latest_reit_implied_cap"] for d in sector_diag}

    # Map healthcare sub-sectors to senior_living_al_mc benchmark proxy
    def _bench_sec(s: str) -> str:
        return "senior_living_al_mc" if s in {"senior_living_il", "skilled_nursing", "medical_office"} else s

    signals: list[GoldPredictionSignal] = []
    stale_rows: list[dict[str, Any]] = []

    for row in latest_argus.itertuples(index=False):
        b_sec = _bench_sec(str(row.sector))
        sector_gap = sec_gap_map.get(b_sec, 0.0)
        reit_cap = sec_reit_cap.get(b_sec, float(row.going_in_cap_rate))
        cap_divergence_bps = (reit_cap - float(row.going_in_cap_rate)) * 10_000.0
        # Blend sector shadow gap with property-level cap-rate divergence vs REIT implied cap
        est_gap_pct = float(np.clip(0.55 * sector_gap - 0.45 * (cap_divergence_bps / 100.0) * 0.14, -0.35, 0.25))
        shadow_nav = float(row.appraised_value) * (1.0 + est_gap_pct)
        dollar_gap = shadow_nav - float(row.appraised_value)

        if est_gap_pct <= -0.07:
            tier = RiskTier.RED
            action = (
                "Appraisal appears materially stale above clearing market; flag for Valuations "
                "Committee review before open-end redemption pricing or disposition"
            )
        elif est_gap_pct <= -0.03:
            tier = RiskTier.AMBER
            action = "Monitor cap-rate drift vs. REIT/CompStak comps ahead of next appraisal cycle"
        elif est_gap_pct >= 0.05:
            tier = RiskTier.OPPORTUNITY
            action = "Clearing market leads lagged appraisal upward; consider holding or selective refinance"
        else:
            tier = RiskTier.GREEN
            action = "Appraised mark closely aligned with desmoothed clearing value"

        stale_rows.append(
            {
                "property_master_id": row.property_master_id,
                "property_name": row.property_name,
                "fund_id": row.fund_id,
                "sector": row.sector,
                "metro_name": row.metro_name,
                "appraised_value_usd": float(row.appraised_value),
                "shadow_nav_usd": round(shadow_nav, 0),
                "shadow_nav_gap_usd": round(dollar_gap, 0),
                "shadow_nav_gap_pct": round(est_gap_pct, 4),
                "argus_cap_rate": float(row.going_in_cap_rate),
                "reit_implied_cap_rate": reit_cap,
                "risk_tier": tier.value,
            }
        )

        signals.append(
            GoldPredictionSignal(
                run_id=run_id,
                model_id="1.5_shadow_nav_appraisal_lag",
                pillar=ModelPillar.LANDMINE_RADAR,
                entity_type="property",
                entity_id=str(row.property_master_id),
                entity_name=str(row.property_name),
                fund_id=str(row.fund_id),
                sector=str(row.sector),
                as_of_date=latest_dt,
                horizon_quarters=2,
                metric_name="shadow_nav_gap_pct",
                point_estimate=round(est_gap_pct, 4),
                lower_bound_p10=round(est_gap_pct - 0.045, 4),
                upper_bound_p90=round(est_gap_pct + 0.045, 4),
                benchmark_value=0.0,
                alpha_or_gap=round(est_gap_pct, 4),
                risk_tier=tier,
                primary_driver=(
                    f"ARGUS Cap={row.going_in_cap_rate*100:.2f}% vs REIT Implied={reit_cap*100:.2f}% | "
                    f"Desmoothed Sector Gap={sector_gap*100:+.1f}%"
                ),
                recommended_action=action,
                estimated_dollar_impact=round(abs(dollar_gap), 2),
            )
        )

    stale_df = pd.DataFrame(stale_rows).sort_values("shadow_nav_gap_pct")
    sector_df = pd.DataFrame(sector_diag)

    backtest = ModelBacktestMetric(
        run_id=run_id,
        model_id="1.5_shadow_nav_appraisal_lag",
        pillar=ModelPillar.LANDMINE_RADAR,
        validation_method="Expanding-Window Walk-Forward Ridge Nowcast (1Q Embargo)",
        n_folds=len(splits),
        embargo_periods=1,
        primary_metric_name="walk_forward_rmse_qtr_ret",
        primary_metric_value=round(wf_rmse, 4),
        baseline_metric_value=round(naive_rmse, 4),
        economic_lift_summary=(
            f"Nowcast RMSE={wf_rmse*100:.2f}% vs {naive_rmse*100:.2f}% lagged NCREIF "
            f"({(1 - wf_rmse/naive_rmse)*100:.1f}% error reduction across {len(splits)} walk-forward folds)"
        ),
    )

    return {
        "signals": signals,
        "stale_df": stale_df,
        "sector_df": sector_df,
        "timeseries_df": panel,
        "backtest": backtest,
    }
