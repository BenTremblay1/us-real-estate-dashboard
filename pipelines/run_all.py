"""End-to-End Orchestrator for the $150B PERE Predictive Analytics Platform (v2).

Executes the complete medallion analytics pipeline:
  1. Phase 1 Public Ingestion (FRED macro basket, CMS Senior Living, Census ACS 75+/85+)
  2. Swappable Staged Lakehouse (Synthetic $150B sandbox by default; swap via --staged-dir)
  3. All 14 Flagship Predictive Models across all 4 Pillars (with SHAP, Cox PH, MixedLM,
     Spatial Block CV, Walk-Forward Embargo Audits, and ECRI A/B Experiment Design)
  4. Unified Gold Serving Layer (`data/04_gold/gold_signals.parquet` + JSON)
  5. Power BI / Tableau Star-Schema CSV Exports (`outputs/bi_exports/`)
  6. Live Command Center v2 Data Bundle (`data/04_gold/command_center_bundle.json`)

Usage:
    python3 pipelines/run_all.py
    python3 pipelines/run_all.py --staged-dir data/02_staged/production --skip-synthetic
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from pere_analytics.connectors.warehouse import LocalLakehouseStore
from pere_analytics.schemas.contracts import GoldPredictionSignal, ModelBacktestMetric


def _load_module(rel_path: str, mod_name: str) -> Any:
    path = REPO_ROOT / rel_path
    spec = importlib.util.spec_from_file_location(mod_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load module at {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _df_to_records_clean(df: pd.DataFrame, limit: int | None = None) -> list[dict[str, Any]]:
    sub = df.head(limit) if limit is not None else df
    return json.loads(sub.to_json(orient="records", date_format="iso"))


def run_platform(
    staged_dir: Path | str | None = None,
    skip_synthetic: bool = False,
    skip_public: bool = False,
) -> dict[str, Any]:
    """Execute the full end-to-end PERE predictive analytics pipeline."""
    run_id = datetime.now(UTC).strftime("run_%Y%m%d_%H%M%S")
    data_root = REPO_ROOT / "data"
    staged = Path(staged_dir) if staged_dir else (data_root / "02_staged" / "synthetic")
    gold_dir = data_root / "04_gold"
    bi_dir = REPO_ROOT / "outputs" / "bi_exports"
    gold_dir.mkdir(parents=True, exist_ok=True)
    bi_dir.mkdir(parents=True, exist_ok=True)

    print(f"=== PERE Predictive Analytics Platform Orchestrator v2 ({run_id}) ===")

    # 1. Phase 1 Public Ingestion
    public_status: dict[str, Any] = {}
    if not skip_public:
        fred_mod = _load_module("pipelines/public/fred_macro.py", "fred_macro")
        cms_mod = _load_module("pipelines/public/cms_senior_living.py", "cms_senior_living")
        census_mod = _load_module("pipelines/public/census_demographics.py", "census_demographics")
        public_status["fred"] = fred_mod.run_ingestion(data_root=data_root)
        public_status["cms"] = cms_mod.run_ingestion(data_root=data_root)
        public_status["census"] = census_mod.run_ingestion(data_root=data_root)

    # 2. Swappable Synthetic Sandbox (skip when live internal/vendor staged tables exist)
    if not skip_synthetic:
        synth_mod = _load_module("pipelines/synthetic/generate_portfolio.py", "generate_portfolio")
        synth_mod.generate_all(output_dir=staged)

    # 3. Load & Execute All 14 Flagship Predictive Engines across 4 Pillars
    m_debt = _load_module("models/01_landmine_radar/debt_maturity_cliff.py", "debt_maturity_cliff")
    m_sl_dist = _load_module("models/01_landmine_radar/senior_living_operator_distress.py", "senior_living_operator_distress")
    m_roll_opex = _load_module("models/01_landmine_radar/rollover_and_opex_radar.py", "rollover_and_opex_radar")
    m_shadow = _load_module("models/01_landmine_radar/shadow_nav_appraisal_lag.py", "shadow_nav_appraisal_lag")
    m_cmbs = _load_module("models/01_landmine_radar/cmbs_distressed_sourcing.py", "cmbs_distressed_sourcing")
    m_supply = _load_module("models/02_alpha_discovery/supply_wave_inflection.py", "supply_wave_inflection")
    m_hier = _load_module("models/02_alpha_discovery/hierarchical_beta_vs_alpha.py", "hierarchical_beta_vs_alpha")
    m_rot = _load_module("models/02_alpha_discovery/sector_rotation_allocator.py", "sector_rotation_allocator")
    m_brinson = _load_module("models/02_alpha_discovery/ncreif_portfolio_attribution.py", "ncreif_portfolio_attribution")
    m_ecri = _load_module("models/03_operational_levers/self_storage_ecri_engine.py", "self_storage_ecri_engine")
    m_ab = _load_module("models/03_operational_levers/ecri_ab_experiment_designer.py", "ecri_ab_experiment_designer")
    m_sl_capex = _load_module("models/03_operational_levers/senior_living_margin_and_capex_roi.py", "senior_living_margin_and_capex_roi")
    m_ic = _load_module("models/04_underwriting_calibration/ic_bias_and_argus_audit.py", "ic_bias_and_argus_audit")

    r_debt = m_debt.run_debt_maturity_cliff(staged_dir=staged, run_id=run_id)
    r_sl_dist = m_sl_dist.run_senior_living_distress_radar(staged_dir=staged, run_id=run_id)
    r_roll_opex = m_roll_opex.run_rollover_and_opex_radar(staged_dir=staged, run_id=run_id)
    r_shadow = m_shadow.run_shadow_nav_nowcaster(staged_dir=staged, run_id=run_id)
    r_supply = m_supply.run_supply_wave_nowcaster(staged_dir=staged, run_id=run_id)
    r_cmbs = m_cmbs.run_cmbs_distressed_sourcing(
        staged_dir=staged, submarket_forecast_df=r_supply["detail_df"], run_id=run_id
    )
    r_hier = m_hier.run_hierarchical_beta_vs_alpha(staged_dir=staged, run_id=run_id)
    r_rot = m_rot.run_sector_rotation_allocator(staged_dir=staged, run_id=run_id)
    r_brinson = m_brinson.run_ncreif_portfolio_attribution(staged_dir=staged, run_id=run_id)
    r_ecri = m_ecri.run_self_storage_ecri_engine(staged_dir=staged, run_id=run_id)
    r_ab = m_ab.design_ecri_ab_pilot(staged_dir=staged)
    r_sl_capex = m_sl_capex.run_senior_margin_and_capex_roi(staged_dir=staged, run_id=run_id)
    r_ic = m_ic.run_ic_bias_and_argus_audit(staged_dir=staged, run_id=run_id)

    all_signals: list[GoldPredictionSignal] = [
        *r_debt["signals"],
        *r_sl_dist["signals"],
        *r_roll_opex["rollover_signals"],
        *r_roll_opex["opex_signals"],
        *r_shadow["signals"],
        *r_cmbs["signals"],
        *r_supply["signals"],
        *r_hier["signals"],
        *r_rot["signals"],
        *r_brinson["signals"],
        *r_ecri["signals"],
        *r_sl_capex["sl_signals"],
        *r_sl_capex["capex_signals"],
        *r_ic["signals"],
    ]

    all_backtests: list[ModelBacktestMetric] = [
        r_debt["backtest"],
        r_sl_dist["backtest"],
        *r_roll_opex["backtests"],
        r_shadow["backtest"],
        r_cmbs["backtest"],
        r_supply["backtest"],
        r_hier["backtest"],
        r_rot["backtest"],
        r_brinson["backtest"],
        r_ecri["backtest"],
        *r_sl_capex["backtests"],
        r_ic["backtest"],
    ]

    # 4. Write Unified Gold Layer
    store = LocalLakehouseStore(data_root=data_root)
    store.write_records("04_gold", "gold_signals.jsonl", all_signals)
    signals_df = pd.DataFrame([s.model_dump() for s in all_signals])
    signals_df.to_parquet(gold_dir / "gold_signals.parquet", index=False)

    backtests_df = pd.DataFrame([b.model_dump() for b in all_backtests])
    backtests_df.to_parquet(gold_dir / "backtest_audit.parquet", index=False)

    # 5. Export 22 Star-Schema CSVs for Power BI, Tableau, & DuckDB Warehouse
    props_df = pd.read_parquet(staged / "properties.parquet")
    exports: dict[str, pd.DataFrame] = {
        "dim_property": props_df,
        "dim_operator_alpha": r_hier["operator_df"],
        "dim_submarket_supply_clock": r_supply["detail_df"],
        "fact_gold_signals": signals_df,
        "fact_debt_maturity_cliff": r_debt["detail_df"],
        "fact_senior_living_distress": r_sl_dist["detail_df"],
        "fact_shadow_nav_sector": r_shadow["sector_df"],
        "fact_shadow_nav_property": r_shadow["stale_df"],
        "fact_cmbs_distressed_sourcing": r_cmbs["detail_df"],
        "fact_tenant_rollover": r_roll_opex["rollover_df"],
        "fact_opex_drift": r_roll_opex["opex_df"],
        "fact_sector_rotation": r_rot["sector_df"],
        "fact_ncreif_fund_attribution": r_brinson["fund_attribution_df"],
        "fact_ncreif_sector_attribution": r_brinson["sector_attribution_df"],
        "fact_self_storage_ecri": r_ecri["facility_df"],
        "fact_ecri_ab_assignments": r_ab["assignment_df"],
        "fact_ecri_ab_power": r_ab["power_df"],
        "fact_senior_living_margin": r_sl_capex["sl_margin_df"],
        "fact_value_add_capex_did": r_sl_capex["capex_df"],
        "fact_ic_bias_team_audit": r_ic["team_audit_df"],
        "fact_ic_bias_sector_audit": r_ic["sector_audit_df"],
        "fact_backtest_metrics": backtests_df,
    }
    for name, df_exp in exports.items():
        df_exp.to_csv(bi_dir / f"{name}.csv", index=False)

    # 6. Build 16-MSA Geospatial Summary for the v2 Interactive US Map
    metro_geo = (
        props_df.groupby(["cbsa_code", "metro_name"], as_index=False)
        .agg(
            lat=("latitude", "mean"),
            lon=("longitude", "mean"),
            gav_usd=("gav_usd", "sum"),
            asset_count=("property_master_id", "count"),
        )
        .merge(
            r_debt["detail_df"].groupby("metro_name", as_index=False)["expected_equity_cure_usd"].sum(),
            on="metro_name",
            how="left",
        )
        .merge(
            r_supply["detail_df"].groupby("metro_name", as_index=False)["pred_fwd_4q_rent_yoy"].mean(),
            on="metro_name",
            how="left",
        )
        .merge(
            r_sl_dist["detail_df"].groupby("metro_name", as_index=False)["value_at_risk_usd"].sum().rename(
                columns={"value_at_risk_usd": "senior_var_usd"}
            ),
            on="metro_name",
            how="left",
        )
        .merge(
            r_cmbs["detail_df"][r_cmbs["detail_df"]["sourcing_quadrant"] == "High-Conviction Rescue / Buy"]
            .groupby("metro_name", as_index=False)["loan_balance_usd"]
            .sum()
            .rename(columns={"loan_balance_usd": "cmbs_rescue_usd"}),
            on="metro_name",
            how="left",
        )
        .fillna(0.0)
    )

    fund_summary = (
        props_df.groupby(["fund_id", "fund_strategy"], as_index=False)
        .agg(assets=("property_master_id", "count"), gav_usd=("gav_usd", "sum"))
        .sort_values("gav_usd", ascending=False)
    )
    debt_wall_by_yr = (
        r_debt["detail_df"]
        .groupby("maturity_year", as_index=False)
        .agg(
            total_debt_usd=("principal_balance_usd", "sum"),
            expected_cure_usd=("expected_equity_cure_usd", "sum"),
            p90_cure_usd=("p90_equity_cure_usd", "sum"),
            red_loans=("risk_tier", lambda s: int((s == "red").sum())),
            loan_count=("loan_id", "count"),
        )
        .sort_values("maturity_year")
    )
    ts_df = r_shadow["timeseries_df"][
        ["sector", "period_end_date", "ncreif_reported_return_qtr", "desmoothed_return_qtr", "cum_reported_idx", "cum_shadow_idx"]
    ].copy()
    ts_df["period_end_date"] = ts_df["period_end_date"].astype(str)

    top_landmines = (
        signals_df[signals_df["risk_tier"] == "red"]
        .sort_values("estimated_dollar_impact", ascending=False)
        .head(20)
    )
    top_alpha = (
        signals_df[signals_df["risk_tier"] == "opportunity"]
        .sort_values("estimated_dollar_impact", ascending=False)
        .head(20)
    )

    firm_attr = r_brinson["fund_attribution_df"][
        r_brinson["fund_attribution_df"]["fund_id"] == "FIRM_TOTAL_150B"
    ].iloc[0]

    bundle = {
        "meta": {
            "run_id": run_id,
            "generated_at_utc": datetime.now(UTC).isoformat(),
            "data_source_mode": "SYNTHETIC_150B_SANDBOX" if not skip_synthetic else str(staged),
            "total_gav_usd": float(props_df["gav_usd"].sum()),
            "total_properties": len(props_df),
            "total_debt_usd": float(r_debt["summary"]["total_debt_usd"]),
            "total_gold_signals": len(all_signals),
            "red_signal_count": int((signals_df["risk_tier"] == "red").sum()),
            "amber_signal_count": int((signals_df["risk_tier"] == "amber").sum()),
            "opportunity_signal_count": int((signals_df["risk_tier"] == "opportunity").sum()),
            "public_ingestion": public_status,
        },
        "kpis": {
            "expected_equity_cure_usd": r_debt["summary"]["expected_equity_cure_usd"],
            "p90_equity_cure_usd": r_debt["summary"]["p90_equity_cure_usd"],
            "red_loans": r_debt["summary"]["red_loan_count"],
            "senior_living_var_usd": float(r_sl_dist["detail_df"]["value_at_risk_usd"].sum()),
            "senior_living_red_count": int((r_sl_dist["detail_df"]["risk_tier"] == "red").sum()),
            "storage_ecri_noi_lift_usd": r_ecri["summary"]["annual_noi_lift_usd"],
            "storage_ecri_val_lift_usd": r_ecri["summary"]["capitalized_value_lift_usd"],
            "storage_ecri_lift_bps": r_ecri["summary"]["avg_lift_bps"],
            "senior_margin_ebitdar_lift_usd": float(r_sl_capex["sl_margin_df"]["total_ebitdar_lift_usd"].sum()),
            "low_roi_capex_usd": float(
                r_sl_capex["capex_df"].loc[r_sl_capex["capex_df"]["risk_tier"] == "red", "reno_capex_usd"].sum()
            ),
            "cmbs_rescue_volume_usd": r_cmbs["summary"]["rescue_debt_volume_usd"],
            "cmbs_rescue_count": r_cmbs["summary"]["rescue_target_count"],
            "cmbs_rescue_discount_usd": r_cmbs["summary"]["rescue_est_discount_usd"],
            "ncreif_active_excess_bps": float(firm_attr["active_excess_bps"]),
            "mixedlm_operator_icc_pct": float(r_hier["mixedlm_diagnostics"]["operator_icc_pct"]),
            "shadow_nav_net_gap_usd": float(r_shadow["stale_df"]["shadow_nav_gap_usd"].sum()),
        },
        "quant_diagnostics": {
            "senior_living_shap": r_sl_dist["global_shap"],
            "senior_living_cox": r_sl_dist["cox_survival"],
            "supply_wave_shap": r_supply["global_shap"],
            "supply_wave_spatial_rmse": r_supply["spatial_rmse"],
            "mixedlm_operator": r_hier["mixedlm_diagnostics"],
            "ecri_ab_summary": r_ab["summary"],
        },
        "funds": _df_to_records_clean(fund_summary),
        "metro_geo_summary": _df_to_records_clean(metro_geo),
        "backtests": _df_to_records_clean(backtests_df),
        "top_landmines": _df_to_records_clean(top_landmines),
        "top_alpha": _df_to_records_clean(top_alpha),
        "debt_wall_by_year": _df_to_records_clean(debt_wall_by_yr),
        "debt_top_loans": _df_to_records_clean(r_debt["detail_df"], limit=20),
        "senior_distress_facilities": _df_to_records_clean(r_sl_dist["detail_df"], limit=20),
        "senior_distress_operators": _df_to_records_clean(r_sl_dist["operator_summary_df"]),
        "shadow_nav_sectors": _df_to_records_clean(r_shadow["sector_df"]),
        "shadow_nav_timeseries": _df_to_records_clean(ts_df),
        "cmbs_sourcing_targets": _df_to_records_clean(r_cmbs["detail_df"], limit=24),
        "rollover_top_leases": _df_to_records_clean(r_roll_opex["rollover_df"], limit=14),
        "opex_top_outliers": _df_to_records_clean(r_roll_opex["opex_df"], limit=14),
        "submarket_supply_clock": _df_to_records_clean(r_supply["detail_df"]),
        "operator_alpha": _df_to_records_clean(r_hier["operator_df"]),
        "sector_rotation": _df_to_records_clean(r_rot["sector_df"]),
        "ncreif_fund_attribution": _df_to_records_clean(r_brinson["fund_attribution_df"]),
        "ncreif_sector_attribution": _df_to_records_clean(r_brinson["sector_attribution_df"]),
        "storage_ecri_cohorts": _df_to_records_clean(r_ecri["cohort_summary_df"]),
        "storage_ecri_facilities": _df_to_records_clean(r_ecri["facility_df"], limit=15),
        "ecri_ab_balance": _df_to_records_clean(r_ab["balance_df"]),
        "ecri_ab_power": _df_to_records_clean(r_ab["power_df"]),
        "senior_margin_facilities": _df_to_records_clean(r_sl_capex["sl_margin_df"], limit=14),
        "value_add_capex_did": _df_to_records_clean(r_sl_capex["capex_df"]),
        "ic_bias_teams": _df_to_records_clean(r_ic["team_audit_df"]),
        "ic_bias_sectors": _df_to_records_clean(r_ic["sector_audit_df"]),
    }

    bundle_path = gold_dir / "command_center_bundle.json"
    bundle_path.write_text(json.dumps(bundle, indent=2), encoding="utf-8")

    print("\n--- Walk-Forward, Survival, MixedLM & Causal Validation Audit (14 Models) ---")
    for bt in all_backtests:
        print(f"  [{bt.model_id}] {bt.economic_lift_summary}")

    print(
        f"\n[DONE] Emitted {len(all_signals)} GoldPredictionSignals -> {gold_dir / 'gold_signals.parquet'}\n"
        f"       Exported {len(exports)} Star-Schema BI tables -> {bi_dir}\n"
        f"       Built v2 Command Center JSON bundle -> {bundle_path}"
    )
    return bundle


def main() -> None:
    parser = argparse.ArgumentParser(description="Run end-to-end PERE predictive analytics platform v2.")
    parser.add_argument("--staged-dir", default=None, help="Override staged Parquet directory to swap in live internal/vendor data.")
    parser.add_argument("--skip-synthetic", action="store_true", help="Skip synthetic generation (use real staged tables).")
    parser.add_argument("--skip-public", action="store_true", help="Skip Phase 1 public API ingestion.")
    args = parser.parse_args()
    run_platform(
        staged_dir=args.staged_dir,
        skip_synthetic=args.skip_synthetic,
        skip_public=args.skip_public,
    )


if __name__ == "__main__":
    main()
