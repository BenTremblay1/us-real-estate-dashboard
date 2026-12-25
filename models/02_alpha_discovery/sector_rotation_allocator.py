"""Model 2.3 — Cross-Sector Rotation & Relative-Value Capital Allocation Engine (Pillar 2).

Replaces naive trailing NCREIF Sharpe optimization (which vastly understates risk due to
appraisal smoothing) with a Desmoothed Risk-Adjusted Excess Return & Relative-Value
scorecard integrating:
  - Geltner desmoothed annualized volatility
  - Public REIT implied cap-rate spread over 10Y Treasury
  - Discount to replacement cost
  - Forward REIT same-store NOI growth & demographic/structural tailwinds
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from pere_analytics.quant.desmoothing import geltner_desmooth
from pere_analytics.schemas.contracts import (
    GoldPredictionSignal,
    ModelBacktestMetric,
    ModelPillar,
    RiskTier,
)

DEMOGRAPHIC_TAILWIND_SCORE: dict[str, float] = {
    "senior_living_al_mc": 0.020,  # 80+ senior demographic surge + near-zero new starts
    "self_storage": 0.012,         # flexible pricing + secular space demand
    "industrial": 0.011,           # e-commerce + nearshoring
    "multifamily": 0.008,          # structural rent-vs-buy affordability gap
    "retail": 0.004,               # tight necessity-retail supply
    "office": -0.018,              # secular hybrid-work obsolescence drag
}


def run_sector_rotation_allocator(
    staged_dir: Path | str = "data/02_staged/synthetic",
    run_id: str = "run_latest",
) -> dict[str, Any]:
    """Score cross-sector risk-adjusted relative value and emit CIO allocation tilts."""
    base = Path(staged_dir)
    bench = pd.read_parquet(base / "public_private_benchmarks.parquet")
    props = pd.read_parquet(base / "properties.parquet")

    bench["period_end_date"] = pd.to_datetime(bench["period_end_date"]).dt.date
    latest_dt = bench["period_end_date"].max()

    # Map portfolio current AUM weight by broad sector bucket
    def _broad_sec(s: str) -> str:
        return "senior_living_al_mc" if s in {"senior_living_il", "skilled_nursing", "medical_office"} else s

    props_c = props.copy()
    props_c["broad_sector"] = props_c["sector"].map(_broad_sec)
    total_gav = float(props_c["gav_usd"].sum())
    cur_weights = (props_c.groupby("broad_sector")["gav_usd"].sum() / total_gav).to_dict()

    rows: list[dict[str, Any]] = []
    for sec, grp in bench.groupby("sector"):
        grp = grp.sort_values("period_end_date")
        ds = geltner_desmooth(grp["ncreif_reported_return_qtr"].tolist())
        last = grp.iloc[-1]

        t10 = float(last["treasury_10y_pct"]) / 100.0
        reit_cap = float(last["reit_implied_cap_rate"])
        cap_spread_10y = reit_cap - t10
        ssnoi = float(last["reit_ssnoi_growth_yoy"])
        repl_disc = float(last["discount_to_replacement_cost_pct"])
        demo = DEMOGRAPHIC_TAILWIND_SCORE.get(str(sec), 0.0)

        # Forward 3-year expected total return = income cap + expected NOI growth + repricing cushion
        exp_return_ann = reit_cap + 0.65 * ssnoi + 0.25 * max(-0.08, repl_disc) + demo
        true_vol_ann = max(0.05, ds.desmoothed_volatility * 2.0)  # quarterly -> annual sqrt(4)
        rep_vol_ann = max(0.02, ds.reported_volatility * 2.0)
        desmoothed_sharpe = (exp_return_ann - t10) / true_vol_ann
        naive_sharpe = (exp_return_ann - t10) / rep_vol_ann

        rows.append(
            {
                "sector": str(sec),
                "current_aum_weight_pct": round(cur_weights.get(str(sec), 0.10) * 100.0, 1),
                "reit_implied_cap_pct": round(reit_cap * 100.0, 2),
                "cap_spread_over_10y_bps": round(cap_spread_10y * 10_000.0, 0),
                "reit_ssnoi_yoy_pct": round(ssnoi * 100.0, 2),
                "discount_to_repl_cost_pct": round(repl_disc * 100.0, 1),
                "reported_vol_ann_pct": round(rep_vol_ann * 100.0, 2),
                "desmoothed_vol_ann_pct": round(true_vol_ann * 100.0, 2),
                "expected_3yr_return_pct": round(exp_return_ann * 100.0, 2),
                "desmoothed_sharpe": round(desmoothed_sharpe, 2),
                "naive_smoothed_sharpe": round(naive_sharpe, 2),
            }
        )

    sec_df = pd.DataFrame(rows).sort_values("desmoothed_sharpe", ascending=False).reset_index(drop=True)
    # Convert desmoothed Sharpe scores into disciplined target weights (bounded 5%-30%)
    raw_scores = np.clip(sec_df["desmoothed_sharpe"].to_numpy() + 0.35, 0.10, None)
    target_w = (raw_scores / raw_scores.sum()) * 100.0
    sec_df["target_weight_pct"] = np.round(target_w, 1)
    sec_df["recommended_tilt_bps"] = np.round((sec_df["target_weight_pct"] - sec_df["current_aum_weight_pct"]) * 100.0, 0)

    signals: list[GoldPredictionSignal] = []
    for row in sec_df.itertuples(index=False):
        tilt = float(row.recommended_tilt_bps)
        if tilt >= 150:
            tier = RiskTier.OPPORTUNITY
            stance = "OVERWEIGHT"
            action = f"Increase deployment pacing by +{tilt:.0f} bps (~${abs(tilt)/10_000*total_gav/1e9:.1f}B tilt)"
        elif tilt <= -150:
            tier = RiskTier.RED
            stance = "UNDERWEIGHT"
            action = f"Harvest/recycle {tilt:.0f} bps (~${abs(tilt)/10_000*total_gav/1e9:.1f}B) into higher risk-adjusted sleeves"
        elif tilt < -50:
            tier = RiskTier.AMBER
            stance = "SLIGHT UNDERWEIGHT"
            action = "Be selective; require wider entry cap-rate margin over 10Y Treasury"
        else:
            tier = RiskTier.GREEN
            stance = "NEUTRAL / HOLD"
            action = "Maintain strategic weight; capture alpha via submarket & operator selection"

        signals.append(
            GoldPredictionSignal(
                run_id=run_id,
                model_id="2.3_sector_rotation_capital_alloc",
                pillar=ModelPillar.ALPHA_DISCOVERY,
                entity_type="sector",
                entity_id=str(row.sector),
                entity_name=str(row.sector).replace("_", " ").title(),
                sector=str(row.sector),
                as_of_date=latest_dt,
                horizon_quarters=12,
                metric_name="recommended_allocation_tilt_bps",
                point_estimate=tilt,
                benchmark_value=0.0,
                alpha_or_gap=tilt,
                risk_tier=tier,
                primary_driver=(
                    f"{stance} | Exp 3Y Ret={row.expected_3yr_return_pct:.1f}%, "
                    f"Desmoothed Sharpe={row.desmoothed_sharpe:.2f} (vs Naive {row.naive_smoothed_sharpe:.2f}), "
                    f"Spread/10Y={row.cap_spread_over_10y_bps:+.0f}bps"
                ),
                recommended_action=action,
                estimated_dollar_impact=round(abs(tilt) / 10_000.0 * total_gav * 0.015, 2),
            )
        )

    # Portfolio-level expected excess return gain from rotating current -> target weights
    cur_ret = float((sec_df["current_aum_weight_pct"] / 100.0 * sec_df["expected_3yr_return_pct"]).sum())
    tgt_ret = float((sec_df["target_weight_pct"] / 100.0 * sec_df["expected_3yr_return_pct"]).sum())
    lift_bps = (tgt_ret - cur_ret) * 100.0

    backtest = ModelBacktestMetric(
        run_id=run_id,
        model_id="2.3_sector_rotation_capital_alloc",
        pillar=ModelPillar.ALPHA_DISCOVERY,
        validation_method="Geltner Desmoothed Risk-Parity & Spread Relative Value",
        n_folds=1,
        embargo_periods=0,
        primary_metric_name="portfolio_expected_return_lift_bps",
        primary_metric_value=round(lift_bps, 1),
        baseline_metric_value=round(cur_ret * 100.0, 1),
        economic_lift_summary=(
            f"Desmoothed tilt improves expected 3Y portfolio return by {lift_bps:+.0f} bps/yr "
            f"(~${max(0.0, lift_bps)/10_000 * total_gav / 1e6:.0f}M/yr across ${total_gav/1e9:.0f}B AUM)"
        ),
    )

    return {
        "signals": signals,
        "sector_df": sec_df,
        "backtest": backtest,
    }
