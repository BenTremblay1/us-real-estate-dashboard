"""Phase 2 Vendor Adapters: CoStar Submarkets & CompStak Executed Lease Comps.

Normalizes real CoStar quarterly submarket pipeline exports and CompStak executed
commercial lease comp files into canonical ``VendorSubmarketSnapshot`` and
``LeaseRecord`` Parquet tables with automated DQ gate enforcement.
"""

from __future__ import annotations

import re
from datetime import timedelta
from pathlib import Path

import pandas as pd

from pere_analytics.qa.data_quality import DataQualityReport, validate_staged_dataframe
from pere_analytics.schemas.contracts import LeaseRecord, VendorSubmarketSnapshot

SECTOR_ALIASES: dict[str, str] = {
    "multifamily": "multifamily",
    "multi-family": "multifamily",
    "apartment": "multifamily",
    "industrial": "industrial",
    "logistics": "industrial",
    "office": "office",
    "retail": "retail",
    "self storage": "self_storage",
    "self_storage": "self_storage",
    "senior housing": "senior_living_al_mc",
    "senior_living_al_mc": "senior_living_al_mc",
    "senior_living_il": "senior_living_il",
    "medical office": "medical_office",
    "medical_office": "medical_office",
}


def _norm_key(col: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", col.strip().lower()).strip("_")


def _rename_with_aliases(df: pd.DataFrame, aliases: dict[str, tuple[str, ...]]) -> pd.DataFrame:
    lookup = {_norm_key(str(c)): c for c in df.columns}
    rename_map: dict[str, str] = {}
    for target, cand_list in aliases.items():
        for cand in cand_list:
            if cand in lookup:
                rename_map[lookup[cand]] = target
                break
    return df.rename(columns=rename_map)


def ingest_costar_submarkets(
    input_path: Path | str,
    output_dir: Path | str = "data/02_staged/vendor",
    release_lag_days: int = 25,
) -> tuple[pd.DataFrame, DataQualityReport]:
    """Ingest a CoStar submarket quarterly export into validated VendorSubmarketSnapshot Parquet."""
    src = Path(input_path)
    raw = pd.read_excel(src) if src.suffix.lower() in {".xlsx", ".xls"} else pd.read_csv(src)
    aliases = {
        "period_end_date": ("period_end_date", "period", "quarter_end", "date"),
        "available_date": ("available_date", "release_date"),
        "submarket_id": ("submarket_id", "submarket_code", "submarket_cluster_id"),
        "cbsa_code": ("cbsa_code", "cbsa", "msa_code"),
        "metro_name": ("metro_name", "market_name", "market", "msa"),
        "submarket_name": ("submarket_name", "submarket"),
        "sector": ("sector", "property_type", "asset_class_type"),
        "under_construction_pct": ("under_construction_pct", "under_constr_pct_inv", "uc_pct"),
        "deliveries_pct_4q": ("deliveries_pct_4q", "deliveries_pct", "net_deliveries_pct"),
        "permits_yoy_pct": ("permits_yoy_pct", "permits_yoy"),
        "asking_rent_growth_yoy": ("asking_rent_growth_yoy", "market_asking_rent_growth_12m", "asking_rent_yoy"),
        "effective_rent_growth_yoy": ("effective_rent_growth_yoy", "market_effective_rent_growth_12m", "eff_rent_yoy"),
        "concession_months": ("concession_months", "free_rent_months", "concessions"),
        "vacancy_rate": ("vacancy_rate", "vacancy_pct", "vacancy"),
        "market_cap_rate": ("market_cap_rate", "market_cap", "cap_rate"),
        "qcew_sector_job_growth_yoy": ("qcew_sector_job_growth_yoy", "job_growth_yoy", "employment_yoy"),
    }
    df = _rename_with_aliases(raw, aliases).copy()
    df["period_end_date"] = pd.to_datetime(df["period_end_date"], errors="coerce").dt.date
    if "available_date" not in df.columns:
        df["available_date"] = df["period_end_date"].map(
            lambda d: d + timedelta(days=release_lag_days) if pd.notna(d) else None
        )
    else:
        df["available_date"] = pd.to_datetime(df["available_date"], errors="coerce").dt.date

    df["sector"] = df["sector"].astype(str).str.strip().str.lower().map(lambda s: SECTOR_ALIASES.get(s, s))
    for dec_col in (
        "under_construction_pct",
        "deliveries_pct_4q",
        "permits_yoy_pct",
        "asking_rent_growth_yoy",
        "effective_rent_growth_yoy",
        "vacancy_rate",
        "market_cap_rate",
        "qcew_sector_job_growth_yoy",
    ):
        if dec_col in df.columns:
            num = pd.to_numeric(df[dec_col], errors="coerce")
            if num.abs().median() > 0.5:
                num = num / 100.0
            df[dec_col] = num

    valid_df, bad_df, report = validate_staged_dataframe(
        df,
        VendorSubmarketSnapshot,
        table_name="vendor_submarkets",
        primary_key_cols=("submarket_id", "period_end_date"),
    )
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    valid_df.to_parquet(out / "vendor_submarkets.parquet", index=False)
    if len(bad_df):
        q_dir = out / "_quarantine"
        q_dir.mkdir(parents=True, exist_ok=True)
        bad_df.to_csv(q_dir / "vendor_submarkets_quarantine.csv", index=False)
    return valid_df, report


def ingest_compstak_leases(
    input_path: Path | str,
    output_dir: Path | str = "data/02_staged/vendor",
) -> tuple[pd.DataFrame, DataQualityReport]:
    """Ingest CompStak executed commercial lease comps into validated LeaseRecord Parquet."""
    src = Path(input_path)
    raw = pd.read_excel(src) if src.suffix.lower() in {".xlsx", ".xls"} else pd.read_csv(src)
    aliases = {
        "lease_id": ("lease_id", "comp_id", "compstak_id"),
        "property_master_id": ("property_master_id", "property_id"),
        "tenant_parent_id": ("tenant_parent_id", "tenant_id"),
        "tenant_name": ("tenant_name", "tenant"),
        "tenant_industry": ("tenant_industry", "industry"),
        "sqft": ("sqft", "transaction_sqft", "leased_sf"),
        "pct_of_property_revenue": ("pct_of_property_revenue", "pct_rev"),
        "in_place_rent_psf": ("in_place_rent_psf", "starting_rent", "in_place_rent"),
        "compstak_market_effective_rent_psf": ("compstak_market_effective_rent_psf", "net_effective_rent", "effective_rent"),
        "lease_expiry_date": ("lease_expiry_date", "expiration_date", "expiry_date"),
        "tenant_edf_bps": ("tenant_edf_bps", "edf_bps", "credit_edf"),
        "building_obsolescence_score": ("building_obsolescence_score", "obsolescence_score"),
        "is_subleased_or_dark": ("is_subleased_or_dark", "is_sublease", "dark_flag"),
    }
    df = _rename_with_aliases(raw, aliases).copy()
    df["lease_expiry_date"] = pd.to_datetime(df["lease_expiry_date"], errors="coerce").dt.date
    if "is_subleased_or_dark" not in df.columns:
        df["is_subleased_or_dark"] = False
    if "pct_of_property_revenue" not in df.columns:
        df["pct_of_property_revenue"] = 0.20
    if "tenant_edf_bps" not in df.columns:
        df["tenant_edf_bps"] = 120.0
    if "building_obsolescence_score" not in df.columns:
        df["building_obsolescence_score"] = 40.0

    valid_df, bad_df, report = validate_staged_dataframe(
        df, LeaseRecord, table_name="leases", primary_key_cols=("lease_id",)
    )
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    valid_df.to_parquet(out / "leases.parquet", index=False)
    if len(bad_df):
        q_dir = out / "_quarantine"
        q_dir.mkdir(parents=True, exist_ok=True)
        bad_df.to_csv(q_dir / "leases_quarantine.csv", index=False)
    return valid_df, report
