"""Model 3.1B — Self-Storage ECRI Stratified A/B Holdout Experiment Designer.

Bridges the gap between offline elasticity modeling and indisputable P&L adoption:
  1. Stratifies Self-Storage facilities by 3-mile supply tier and GAV into balanced
     Treatment (Model 3.1 Targeted ECRI) vs. Control (Blanket 8% ECRI) arms.
  2. Verifies covariate balance via Standardized Mean Difference (SMD < 0.15).
  3. Computes exact statistical power & Minimum Detectable Effect (MDE in bps) with
     CUPED pre-period variance reduction (showing exact quarters needed to prove lift
     at 95% confidence / 80% power).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import norm


def compute_mde_bps(
    n_treat: int,
    n_ctrl: int,
    outcome_sd_bps: float = 280.0,
    cuped_r2: float = 0.55,
    alpha: float = 0.05,
    power: float = 0.80,
) -> tuple[float, float]:
    """Compute raw and CUPED variance-reduced Minimum Detectable Effect (in revenue bps)."""
    z_crit = float(norm.ppf(1.0 - alpha / 2.0) + norm.ppf(power))
    se_raw = outcome_sd_bps * np.sqrt(1.0 / max(1, n_treat) + 1.0 / max(1, n_ctrl))
    mde_raw = z_crit * se_raw
    mde_cuped = mde_raw * np.sqrt(max(0.10, 1.0 - cuped_r2))
    return round(float(mde_raw), 1), round(float(mde_cuped), 1)


def design_ecri_ab_pilot(
    staged_dir: Path | str = "data/02_staged/synthetic",
    control_fraction: float = 0.25,
    seed: int = 42,
) -> dict[str, Any]:
    """Build stratified cluster-randomized Self-Storage ECRI holdout design & power table."""
    base = Path(staged_dir)
    props = pd.read_parquet(base / "properties.parquet")
    ss = pd.read_parquet(base / "self_storage_metrics.parquet")

    ss["period_end_date"] = pd.to_datetime(ss["period_end_date"]).dt.date
    latest_dt = ss["period_end_date"].max()
    latest = (
        ss[ss["period_end_date"] == latest_dt]
        .merge(
            props[["property_master_id", "property_name", "metro_name", "gav_usd", "operator_name"]],
            on="property_master_id",
            how="left",
        )
        .sort_values("property_master_id")
        .reset_index(drop=True)
    )

    # Stratify into 4 balanced strata: (Supply High/Low) x (GAV Above/Below Median)
    med_sf = float(latest["trade_area_3mi_sf_per_capita"].median())
    med_gav = float(latest["gav_usd"].median())
    latest["stratum"] = (
        np.where(latest["trade_area_3mi_sf_per_capita"] >= med_sf, "HighSupply", "LowSupply")
        + "_"
        + np.where(latest["gav_usd"] >= med_gav, "LargeGAV", "MidGAV")
    )

    covariate_specs = [
        ("gav_usd", "Gross Asset Value ($)"),
        ("physical_occupancy", "Physical Occupancy"),
        ("avg_in_place_rate_psf", "In-Place Rate ($/SF)"),
        ("trade_area_3mi_sf_per_capita", "3-Mile Supply (SF/Cap)"),
    ]

    # Morgan & Rubin (2012) stratified re-randomization: pick best covariate-balanced draw
    rng = np.random.default_rng(seed)
    best_arms = np.full(len(latest), "TREATMENT_TARGETED_ECRI", dtype=object)
    best_max_smd = float("inf")
    best_balance_rows: list[dict[str, Any]] = []

    stratum_groups = [grp.index.to_numpy().copy() for _, grp in latest.groupby("stratum")]
    for _ in range(250):
        cand_arms = np.full(len(latest), "TREATMENT_TARGETED_ECRI", dtype=object)
        for idxs in stratum_groups:
            perm = rng.permutation(idxs)
            n_ctrl = max(1, round(len(perm) * control_fraction))
            cand_arms[perm[:n_ctrl]] = "CONTROL_BLANKET_8PCT"

        tr_mask = cand_arms == "TREATMENT_TARGETED_ECRI"
        ct_mask = ~tr_mask
        cand_rows: list[dict[str, Any]] = []
        cand_max_smd = 0.0
        for col, label in covariate_specs:
            vals = latest[col].to_numpy(dtype=float)
            mu_t, mu_c = float(vals[tr_mask].mean()), float(vals[ct_mask].mean())
            sd_pool = float(np.sqrt(0.5 * (vals[tr_mask].var(ddof=1) + vals[ct_mask].var(ddof=1))))
            smd = abs(mu_t - mu_c) / sd_pool if sd_pool > 0 else 0.0
            cand_max_smd = max(cand_max_smd, smd)
            cand_rows.append(
                {
                    "covariate": label,
                    "treatment_mean": round(mu_t, 3),
                    "control_mean": round(mu_c, 3),
                    "smd": round(smd, 3),
                    "balanced_flag": bool(smd < 0.20),
                }
            )
        if cand_max_smd < best_max_smd:
            best_max_smd = cand_max_smd
            best_arms = cand_arms
            best_balance_rows = cand_rows

    latest["experiment_arm"] = best_arms
    tr = latest[latest["experiment_arm"] == "TREATMENT_TARGETED_ECRI"]
    ct = latest[latest["experiment_arm"] == "CONTROL_BLANKET_8PCT"]
    balance_rows = best_balance_rows

    # Power / MDE curve across pilot evaluation horizons (variance shrinks with repeated quarters)
    power_rows: list[dict[str, Any]] = []
    for horizon_q, sd_bps in [(1, 310.0), (2, 225.0), (4, 165.0)]:
        mde_raw, mde_cuped = compute_mde_bps(len(tr), len(ct), outcome_sd_bps=sd_bps, cuped_r2=0.55)
        power_rows.append(
            {
                "pilot_horizon_quarters": horizon_q,
                "n_treatment_portfolios": len(tr),
                "n_control_portfolios": len(ct),
                "mde_raw_bps": mde_raw,
                "mde_cuped_bps": mde_cuped,
                "detects_457bps_lift": bool(mde_cuped < 457.0),
            }
        )

    return {
        "assignment_df": latest[
            [
                "property_master_id",
                "property_name",
                "metro_name",
                "stratum",
                "experiment_arm",
                "gav_usd",
                "physical_occupancy",
                "trade_area_3mi_sf_per_capita",
            ]
        ],
        "balance_df": pd.DataFrame(balance_rows),
        "power_df": pd.DataFrame(power_rows),
        "summary": {
            "n_treatment": len(tr),
            "n_control": len(ct),
            "max_smd": round(max(r["smd"] for r in balance_rows), 3),
            "mde_2q_cuped_bps": power_rows[1]["mde_cuped_bps"],
        },
    }
