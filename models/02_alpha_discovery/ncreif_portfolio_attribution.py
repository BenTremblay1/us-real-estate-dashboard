"""Model 2.4 — NCREIF ODCE Brinson-Fachler Portfolio Attribution & Desmoothed Tracking Engine.

Decomposes every fund's trailing 4-quarter excess total return vs. the institutional
NCREIF ODCE / Expanded NPI benchmark into three classic LP-reporting pillars plus an
institutional appraisal-lag timing diagnostic:
  1. Sector Allocation Effect: sum_s (w_p,s - w_b,s) * (R_b,s - R_b)
  2. Asset & Operator Selection Effect: sum_s w_b,s * (R_p,s - R_b,s)
  3. Interaction Effect: sum_s (w_p,s - w_b,s) * (R_p,s - R_b,s)
  4. Desmoothed Shadow-NAV Momentum Gap (Geltner clearing vs. lagged benchmark)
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

# Representative institutional NCREIF ODCE / Expanded NPI benchmark sector weights
NCREIF_BENCHMARK_WEIGHTS: dict[str, float] = {
    "multifamily": 0.28,
    "industrial": 0.31,
    "office": 0.16,
    "retail": 0.12,
    "self_storage": 0.06,
    "senior_living_al_mc": 0.07,
}


def _broad_sector(sec: str) -> str:
    if sec in {"senior_living_il", "skilled_nursing", "medical_office"}:
        return "senior_living_al_mc"
    return sec


def run_ncreif_portfolio_attribution(
    staged_dir: Path | str = "data/02_staged/synthetic",
    run_id: str = "run_latest",
) -> dict[str, Any]:
    """Compute Brinson-Fachler Sector Allocation vs. Asset Selection Attribution vs. NCREIF."""
    base = Path(staged_dir)
    props = pd.read_parquet(base / "properties.parquet")
    fins = pd.read_parquet(base / "financials.parquet")
    argus = pd.read_parquet(base / "argus_valuations.parquet")
    bench = pd.read_parquet(base / "public_private_benchmarks.parquet")

    fins["period_end_date"] = pd.to_datetime(fins["period_end_date"]).dt.date
    argus["period_end_date"] = pd.to_datetime(argus["period_end_date"]).dt.date
    bench["period_end_date"] = pd.to_datetime(bench["period_end_date"]).dt.date

    latest_dt = fins["period_end_date"].max()
    ordered_q = sorted(fins["period_end_date"].unique())
    t4_dates = ordered_q[-4:]
    start_val_dt = ordered_q[-5] if len(ordered_q) >= 5 else ordered_q[0]

    # 1. Benchmark trailing 4Q reported & Geltner desmoothed returns by sector
    bench_sec_ret: dict[str, float] = {}
    bench_sec_desmoothed: dict[str, float] = {}
    for sec, grp in bench.groupby("sector"):
        g = grp.sort_values("period_end_date")
        t4_rep = g[g["period_end_date"].isin(t4_dates)]["ncreif_reported_return_qtr"].to_numpy()
        comp_rep = float(np.prod(1.0 + t4_rep) - 1.0)
        ds = geltner_desmooth(g["ncreif_reported_return_qtr"].tolist())
        t4_ds = np.array(ds.desmoothed_returns[-4:])
        comp_ds = float(np.prod(1.0 + t4_ds) - 1.0)
        bench_sec_ret[str(sec)] = comp_rep
        bench_sec_desmoothed[str(sec)] = comp_ds

    bench_total_ret = sum(
        NCREIF_BENCHMARK_WEIGHTS[s] * bench_sec_ret.get(s, 0.0) for s in NCREIF_BENCHMARK_WEIGHTS
    )

    # 2. Trailing 4Q Property Total Return = (T4 NOI + Ending Appraised - Beginning Appraised) / Beginning Appraised
    t4_noi = (
        fins[fins["period_end_date"].isin(t4_dates)]
        .groupby("property_master_id")["noi_actual"]
        .sum()
        .rename("t4_noi")
    )
    beg_val = (
        argus[argus["period_end_date"] == start_val_dt]
        .set_index("property_master_id")["appraised_value"]
        .rename("beg_val")
    )
    end_val = (
        argus[argus["period_end_date"] == latest_dt]
        .set_index("property_master_id")["appraised_value"]
        .rename("end_val")
    )

    p_ret = (
        props[["property_master_id", "fund_id", "fund_strategy", "sector", "gav_usd"]]
        .merge(t4_noi, on="property_master_id", how="left")
        .merge(beg_val, on="property_master_id", how="left")
        .merge(end_val, on="property_master_id", how="left")
    )
    p_ret["broad_sector"] = p_ret["sector"].map(_broad_sector)
    p_ret["prop_total_ret_4q"] = (
        p_ret["t4_noi"] + (p_ret["end_val"] - p_ret["beg_val"])
    ) / p_ret["beg_val"].replace(0, np.nan)
    p_ret["prop_total_ret_4q"] = p_ret["prop_total_ret_4q"].fillna(0.05)

    # 3. Brinson-Fachler Decomposition per Fund AND Firm-Wide Total
    fund_groups: list[tuple[str, pd.DataFrame]] = [("FIRM_TOTAL_150B", p_ret)] + [
        (str(fid), g) for fid, g in p_ret.groupby("fund_id")
    ]

    fund_rows: list[dict[str, Any]] = []
    sector_attr_rows: list[dict[str, Any]] = []
    signals: list[GoldPredictionSignal] = []

    for fund_label, fg in fund_groups:
        tot_gav = float(fg["gav_usd"].sum())
        alloc_eff = 0.0
        select_eff = 0.0
        interact_eff = 0.0
        port_ret = 0.0
        shadow_timing_gap = 0.0

        for sec, wb in NCREIF_BENCHMARK_WEIGHTS.items():
            sg = fg[fg["broad_sector"] == sec]
            wp = float(sg["gav_usd"].sum()) / tot_gav if tot_gav > 0 else 0.0
            rb = bench_sec_ret.get(sec, 0.0)
            rds = bench_sec_desmoothed.get(sec, rb)
            if len(sg) and sg["gav_usd"].sum() > 0:
                rp = float(np.average(sg["prop_total_ret_4q"], weights=sg["gav_usd"]))
            else:
                rp = rb

            a_s = (wp - wb) * (rb - bench_total_ret)
            sel_s = wb * (rp - rb)
            int_s = (wp - wb) * (rp - rb)

            alloc_eff += a_s
            select_eff += sel_s
            interact_eff += int_s
            port_ret += wp * rp
            shadow_timing_gap += wp * (rds - rb)

            if fund_label == "FIRM_TOTAL_150B":
                sector_attr_rows.append(
                    {
                        "sector": sec,
                        "portfolio_weight_pct": round(wp * 100.0, 1),
                        "ncreif_weight_pct": round(wb * 100.0, 1),
                        "active_weight_bps": round((wp - wb) * 10_000.0, 0),
                        "portfolio_ret_4q_pct": round(rp * 100.0, 2),
                        "ncreif_ret_4q_pct": round(rb * 100.0, 2),
                        "allocation_effect_bps": round(a_s * 10_000.0, 0),
                        "selection_effect_bps": round(sel_s * 10_000.0, 0),
                        "interaction_bps": round(int_s * 10_000.0, 0),
                        "total_active_bps": round((a_s + sel_s + int_s) * 10_000.0, 0),
                    }
                )

        active_ret = port_ret - bench_total_ret
        active_bps = active_ret * 10_000.0
        alloc_bps = alloc_eff * 10_000.0
        select_bps = select_eff * 10_000.0
        interact_bps = interact_eff * 10_000.0
        shadow_bps = shadow_timing_gap * 10_000.0

        fund_rows.append(
            {
                "fund_id": fund_label,
                "gav_usd": round(tot_gav, 0),
                "portfolio_ret_4q_pct": round(port_ret * 100.0, 2),
                "ncreif_benchmark_4q_pct": round(bench_total_ret * 100.0, 2),
                "active_excess_bps": round(active_bps, 0),
                "allocation_effect_bps": round(alloc_bps, 0),
                "selection_effect_bps": round(select_bps, 0),
                "interaction_effect_bps": round(interact_bps, 0),
                "shadow_clearing_lead_bps": round(shadow_bps, 0),
            }
        )

        if fund_label != "FIRM_TOTAL_150B":
            tier = (
                RiskTier.OPPORTUNITY
                if active_bps >= 100
                else (RiskTier.RED if active_bps <= -150 else (RiskTier.AMBER if active_bps < 0 else RiskTier.GREEN))
            )
            signals.append(
                GoldPredictionSignal(
                    run_id=run_id,
                    model_id="2.4_ncreif_brinson_attribution",
                    pillar=ModelPillar.ALPHA_DISCOVERY,
                    entity_type="fund",
                    entity_id=fund_label,
                    entity_name=f"Fund Attribution: {fund_label}",
                    fund_id=fund_label,
                    as_of_date=latest_dt,
                    horizon_quarters=4,
                    metric_name="active_excess_return_vs_ncreif_bps",
                    point_estimate=round(active_bps, 1),
                    benchmark_value=round(bench_total_ret * 10_000.0, 1),
                    alpha_or_gap=round(active_bps, 1),
                    risk_tier=tier,
                    primary_driver=(
                        f"Excess={active_bps:+.0f}bps | Sector Alloc={alloc_bps:+.0f}bps, "
                        f"Asset Selection={select_bps:+.0f}bps, Desmoothed Lead={shadow_bps:+.0f}bps"
                    ),
                    recommended_action=(
                        "Highlight selection alpha in LP quarterly letters & scale top-performing operators"
                        if select_bps >= 50
                        else "Review sector tilt & operator drag vs. NCREIF ODCE peer quartiles"
                    ),
                    estimated_dollar_impact=round(abs(active_ret) * tot_gav, 2),
                )
            )

    fund_df = pd.DataFrame(fund_rows)
    sector_attr_df = pd.DataFrame(sector_attr_rows).sort_values("total_active_bps", ascending=False)
    firm_row = fund_df[fund_df["fund_id"] == "FIRM_TOTAL_150B"].iloc[0]

    backtest = ModelBacktestMetric(
        run_id=run_id,
        model_id="2.4_ncreif_brinson_attribution",
        pillar=ModelPillar.ALPHA_DISCOVERY,
        validation_method="Brinson-Fachler Exact Decomposition + Geltner Desmoothed Timing Audit",
        n_folds=1,
        embargo_periods=0,
        primary_metric_name="firm_active_return_vs_ncreif_bps",
        primary_metric_value=float(firm_row["active_excess_bps"]),
        baseline_metric_value=0.0,
        economic_lift_summary=(
            f"Firm active excess vs NCREIF={firm_row['active_excess_bps']:+.0f} bps "
            f"(Alloc={firm_row['allocation_effect_bps']:+.0f} bps, Selection={firm_row['selection_effect_bps']:+.0f} bps, "
            f"Shadow Lead={firm_row['shadow_clearing_lead_bps']:+.0f} bps)"
        ),
    )

    return {
        "signals": signals,
        "fund_attribution_df": fund_df,
        "sector_attribution_df": sector_attr_df,
        "backtest": backtest,
    }
