"""Phase 3 Production Internal Data Swap-In Adapters (Yardi, Debt, ARGUS, IC, Alt Ops).

Allows immediate swap-in of real corporate CSV/Excel/Snowflake extracts into
``data/02_staged/production/`` with zero model rewrites. Every adapter:
  1. Normalizes common real-world corporate column aliases (Yardi, Chatham, ARGUS, SiteLink).
  2. Enforces point-in-time ``available_date`` close lags to eliminate look-ahead leakage.
  3. Validates every row against ``src/pere_analytics/schemas/contracts.py`` via the
     Institutional DQ Gate, writing clean Parquet and quarantining bad rows with error logs.
"""

from __future__ import annotations

import re
from datetime import timedelta
from pathlib import Path

import pandas as pd

from pere_analytics.qa.data_quality import DataQualityReport, validate_staged_dataframe
from pere_analytics.schemas.contracts import (
    ArgusValuationSnapshot,
    DebtTranche,
    FinancialPeriod,
    PropertyMaster,
    SeniorLivingFacilityMetrics,
    StorageTenantCohort,
    UnderwritingArchiveRecord,
)


def _read_any(path: Path | str) -> pd.DataFrame:
    src = Path(path)
    if src.suffix.lower() in {".xlsx", ".xls"}:
        return pd.read_excel(src)
    if src.suffix.lower() == ".parquet":
        return pd.read_parquet(src)
    return pd.read_csv(src)


def _alias_rename(df: pd.DataFrame, aliases: dict[str, tuple[str, ...]]) -> pd.DataFrame:
    lookup = {re.sub(r"[^a-z0-9]+", "_", str(c).strip().lower()).strip("_"): c for c in df.columns}
    rmap: dict[str, str] = {}
    for target, cands in aliases.items():
        for cand in cands:
            if cand in lookup:
                rmap[lookup[cand]] = target
                break
    return df.rename(columns=rmap)


def _write_validated(
    valid_df: pd.DataFrame,
    bad_df: pd.DataFrame,
    output_dir: Path | str,
    stem: str,
) -> Path:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    pq_path = out / f"{stem}.parquet"
    valid_df.to_parquet(pq_path, index=False)
    if len(bad_df) > 0:
        q_dir = out / "_quarantine"
        q_dir.mkdir(parents=True, exist_ok=True)
        bad_df.to_csv(q_dir / f"{stem}_quarantine.csv", index=False)
    return pq_path


def _parse_bool(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip().str.lower().isin({"true", "1", "yes", "y", "floating", "float"})


def ingest_property_master(
    input_path: Path | str,
    output_dir: Path | str = "data/02_staged/production",
) -> tuple[pd.DataFrame, DataQualityReport]:
    """Ingest canonical PropertyMaster crosswalk extract."""
    df = _alias_rename(
        _read_any(input_path),
        {
            "property_master_id": ("property_master_id", "prop_id", "asset_id", "yardi_code"),
            "property_name": ("property_name", "asset_name", "property"),
            "fund_id": ("fund_id", "fund", "vehicle_id"),
            "fund_strategy": ("fund_strategy", "strategy"),
            "sector": ("sector", "property_type", "asset_type"),
            "metro_name": ("metro_name", "msa", "market"),
            "cbsa_code": ("cbsa_code", "cbsa", "msa_code"),
            "latitude": ("latitude", "lat"),
            "longitude": ("longitude", "lon", "lng"),
            "gav_usd": ("gav_usd", "gav", "gross_asset_value", "market_value"),
        },
    )
    df["cbsa_code"] = df["cbsa_code"].astype(str).str.zfill(5)
    valid_df, bad_df, report = validate_staged_dataframe(
        df, PropertyMaster, "properties", primary_key_cols=("property_master_id",)
    )
    _write_validated(valid_df, bad_df, output_dir, "properties")
    return valid_df, report


def ingest_debt_schedule(
    input_path: Path | str,
    output_dir: Path | str = "data/02_staged/production",
) -> tuple[pd.DataFrame, DataQualityReport]:
    """Ingest Chatham Financial / Treasury Debt Schedule into DebtTranche Parquet."""
    df = _alias_rename(
        _read_any(input_path),
        {
            "loan_id": ("loan_id", "debt_id", "facility_id", "chatham_id"),
            "property_master_id": ("property_master_id", "prop_id", "asset_id"),
            "fund_id": ("fund_id", "fund", "vehicle"),
            "lender_name": ("lender_name", "lender", "servicer"),
            "principal_balance": ("principal_balance", "upb", "loan_balance", "balance_usd"),
            "is_floating": ("is_floating", "rate_type", "floating_flag"),
            "coupon_or_spread_bps": ("coupon_or_spread_bps", "spread_bps", "coupon_bps", "rate_bps"),
            "sofr_cap_strike_bps": ("sofr_cap_strike_bps", "cap_strike_bps", "hedge_strike_bps"),
            "sofr_cap_expiry_date": ("sofr_cap_expiry_date", "cap_expiry", "hedge_maturity"),
            "maturity_date": ("maturity_date", "loan_maturity", "maturity"),
            "amortization_years": ("amortization_years", "amort_yrs", "amortization"),
        },
    )
    df["is_floating"] = _parse_bool(df["is_floating"])
    df["maturity_date"] = pd.to_datetime(df["maturity_date"], errors="coerce").dt.date
    if "sofr_cap_expiry_date" in df.columns:
        df["sofr_cap_expiry_date"] = pd.to_datetime(df["sofr_cap_expiry_date"], errors="coerce").dt.date
    # Auto-convert decimal coupon (e.g. 0.0525 or 5.25%) to bps if needed
    rate_num = pd.to_numeric(df["coupon_or_spread_bps"], errors="coerce")
    if rate_num.median() < 25:
        rate_num = rate_num * (10_000.0 if rate_num.median() < 0.25 else 100.0)
    df["coupon_or_spread_bps"] = rate_num

    valid_df, bad_df, report = validate_staged_dataframe(
        df, DebtTranche, "debt_tranches", primary_key_cols=("loan_id",)
    )
    _write_validated(valid_df, bad_df, output_dir, "debt_tranches")
    return valid_df, report


def ingest_yardi_financials(
    input_path: Path | str,
    output_dir: Path | str = "data/02_staged/production",
    close_lag_days: int = 25,
) -> tuple[pd.DataFrame, DataQualityReport]:
    """Ingest Yardi/MRI quarterly property P&L actuals vs. budget into FinancialPeriod Parquet."""
    df = _alias_rename(
        _read_any(input_path),
        {
            "property_master_id": ("property_master_id", "yardi_prop_code", "prop_id"),
            "period_end_date": ("period_end_date", "quarter_end", "gl_period_end", "period_date"),
            "available_date": ("available_date", "close_date", "post_date"),
            "gross_potential_revenue": ("gross_potential_revenue", "gpr", "gross_rent"),
            "concessions_and_vacancy": ("concessions_and_vacancy", "vacancy_and_concessions", "vac_conc"),
            "effective_gross_income": ("effective_gross_income", "egi", "total_revenue"),
            "opex_insurance": ("opex_insurance", "insurance_exp", "insurance"),
            "opex_property_tax": ("opex_property_tax", "re_tax", "property_taxes"),
            "opex_payroll_and_agency": ("opex_payroll_and_agency", "payroll_exp", "payroll_and_agency"),
            "opex_other": ("opex_other", "other_opex"),
            "noi_actual": ("noi_actual", "actual_noi", "noi"),
            "noi_budget": ("noi_budget", "budget_noi"),
            "capex_spent": ("capex_spent", "capex", "capital_expenditures"),
            "occupancy_rate": ("occupancy_rate", "physical_occupancy", "occ_pct"),
        },
    )
    df["period_end_date"] = pd.to_datetime(df["period_end_date"], errors="coerce").dt.date
    if "available_date" not in df.columns:
        df["available_date"] = df["period_end_date"].map(
            lambda d: d + timedelta(days=close_lag_days) if pd.notna(d) else None
        )
    else:
        df["available_date"] = pd.to_datetime(df["available_date"], errors="coerce").dt.date
    if "occupancy_rate" in df.columns:
        occ = pd.to_numeric(df["occupancy_rate"], errors="coerce")
        df["occupancy_rate"] = occ / 100.0 if occ.median() > 1.5 else occ

    valid_df, bad_df, report = validate_staged_dataframe(
        df,
        FinancialPeriod,
        "financials",
        primary_key_cols=("property_master_id", "period_end_date"),
    )
    _write_validated(valid_df, bad_df, output_dir, "financials")
    return valid_df, report


def ingest_argus_valuations(
    input_path: Path | str,
    output_dir: Path | str = "data/02_staged/production",
    appraisal_lag_days: int = 35,
) -> tuple[pd.DataFrame, DataQualityReport]:
    """Ingest ARGUS Enterprise DCF exports into ArgusValuationSnapshot Parquet."""
    df = _alias_rename(
        _read_any(input_path),
        {
            "property_master_id": ("property_master_id", "argus_property_id", "prop_id"),
            "period_end_date": ("period_end_date", "valuation_date", "as_of_date"),
            "available_date": ("available_date", "signoff_date"),
            "appraised_value": ("appraised_value", "market_value", "argus_value"),
            "going_in_cap_rate": ("going_in_cap_rate", "going_in_cap", "yr1_cap_rate"),
            "exit_cap_rate": ("exit_cap_rate", "terminal_cap_rate", "reversion_cap"),
            "discount_rate": ("discount_rate", "irr_discount_rate", "unlevered_discount_rate"),
            "assumed_market_rent_growth_yr1": ("assumed_market_rent_growth_yr1", "mkt_rent_growth_yr1"),
            "assumed_opex_growth_yr1": ("assumed_opex_growth_yr1", "opex_inflation_yr1"),
            "assumed_renewal_prob": ("assumed_renewal_prob", "renewal_probability"),
            "assumed_downtime_months": ("assumed_downtime_months", "downtime_months"),
        },
    )
    df["period_end_date"] = pd.to_datetime(df["period_end_date"], errors="coerce").dt.date
    if "available_date" not in df.columns:
        df["available_date"] = df["period_end_date"].map(
            lambda d: d + timedelta(days=appraisal_lag_days) if pd.notna(d) else None
        )
    else:
        df["available_date"] = pd.to_datetime(df["available_date"], errors="coerce").dt.date

    valid_df, bad_df, report = validate_staged_dataframe(
        df,
        ArgusValuationSnapshot,
        "argus_valuations",
        primary_key_cols=("property_master_id", "period_end_date"),
    )
    _write_validated(valid_df, bad_df, output_dir, "argus_valuations")
    return valid_df, report


def ingest_ic_underwriting_archive(
    input_path: Path | str,
    output_dir: Path | str = "data/02_staged/production",
) -> tuple[pd.DataFrame, DataQualityReport]:
    """Ingest historical IC acquisition underwriting vs. realized actuals archive."""
    df = _read_any(input_path)
    if "market_rent_surprise_pct" not in df.columns:
        df["market_rent_surprise_pct"] = 0.0
    valid_df, bad_df, report = validate_staged_dataframe(
        df, UnderwritingArchiveRecord, "underwriting_archive", primary_key_cols=("deal_id",)
    )
    _write_validated(valid_df, bad_df, output_dir, "underwriting_archive")
    return valid_df, report


def ingest_storage_ecri_cohorts(
    input_path: Path | str,
    output_dir: Path | str = "data/02_staged/production",
) -> tuple[pd.DataFrame, DataQualityReport]:
    """Ingest anonymized SiteLink / Storable Self-Storage ECRI unit cohorts."""
    df = _read_any(input_path)
    df["period_end_date"] = pd.to_datetime(df["period_end_date"], errors="coerce").dt.date
    if "available_date" not in df.columns:
        df["available_date"] = df["period_end_date"].map(
            lambda d: d + timedelta(days=12) if pd.notna(d) else None
        )
    else:
        df["available_date"] = pd.to_datetime(df["available_date"], errors="coerce").dt.date
    if "housing_mobility_score" not in df.columns:
        df["housing_mobility_score"] = 100.0
    df["is_climate_controlled"] = _parse_bool(df["is_climate_controlled"])

    valid_df, bad_df, report = validate_staged_dataframe(
        df,
        StorageTenantCohort,
        "storage_ecri_cohorts",
        primary_key_cols=("property_master_id", "cohort_id", "period_end_date"),
    )
    _write_validated(valid_df, bad_df, output_dir, "storage_ecri_cohorts")
    return valid_df, report


def ingest_senior_living_ops(
    input_path: Path | str,
    output_dir: Path | str = "data/02_staged/production",
) -> tuple[pd.DataFrame, DataQualityReport]:
    """Ingest Senior Living operator EHR/financial/CMS facility telemetry (zero PHI)."""
    df = _read_any(input_path)
    df["period_end_date"] = pd.to_datetime(df["period_end_date"], errors="coerce").dt.date
    if "available_date" not in df.columns:
        df["available_date"] = df["period_end_date"].map(
            lambda d: d + timedelta(days=28) if pd.notna(d) else None
        )
    else:
        df["available_date"] = pd.to_datetime(df["available_date"], errors="coerce").dt.date

    valid_df, bad_df, report = validate_staged_dataframe(
        df,
        SeniorLivingFacilityMetrics,
        "senior_living_metrics",
        primary_key_cols=("property_master_id", "period_end_date"),
    )
    _write_validated(valid_df, bad_df, output_dir, "senior_living_metrics")
    return valid_df, report
