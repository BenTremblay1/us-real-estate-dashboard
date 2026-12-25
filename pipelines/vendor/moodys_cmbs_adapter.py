"""Phase 2 Vendor Adapter: Moody's Analytics CRE / Trepp External CMBS Maturity Tape.

Normalizes external market CMBS loan surveillance feeds (loan balance, maturity date,
in-place NOI, DSCR, Debt Yield, special servicing status, delinquency, MSA, submarket)
to power Pillar 1 Model 1.6 (External CMBS Distressed Acquisition Sourcing Radar).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd

REQUIRED_CMBS_COLS = [
    "cmbs_loan_id",
    "property_name",
    "sector",
    "metro_name",
    "submarket_id",
    "loan_balance_usd",
    "in_place_noi_usd",
    "coupon_pct",
    "maturity_date",
    "special_servicing_flag",
]

CMBS_ALIASES: dict[str, tuple[str, ...]] = {
    "cmbs_loan_id": ("cmbs_loan_id", "loan_id", "prospectus_loan_id", "trepp_loan_id"),
    "property_name": ("property_name", "asset_name", "collateral_name"),
    "sector": ("sector", "property_type", "collateral_type"),
    "metro_name": ("metro_name", "msa", "city_market"),
    "submarket_id": ("submarket_id", "submarket"),
    "loan_balance_usd": ("loan_balance_usd", "current_balance", "upb", "loan_balance"),
    "in_place_noi_usd": ("in_place_noi_usd", "most_recent_noi", "noi_usd", "noi"),
    "coupon_pct": ("coupon_pct", "note_rate", "interest_rate"),
    "maturity_date": ("maturity_date", "balloon_date", "scheduled_maturity"),
    "special_servicing_flag": ("special_servicing_flag", "in_special_servicing", "ss_flag"),
    "delinquency_status": ("delinquency_status", "loan_status"),
}


def ingest_cmbs_surveillance(
    input_path: Path | str,
    output_dir: Path | str = "data/02_staged/vendor",
) -> dict[str, Any]:
    """Ingest Moody's/Trepp CMBS maturity tape into staged Parquet."""
    src = Path(input_path)
    raw = pd.read_excel(src) if src.suffix.lower() in {".xlsx", ".xls"} else pd.read_csv(src)
    lookup = {re.sub(r"[^a-z0-9]+", "_", str(c).strip().lower()).strip("_"): c for c in raw.columns}
    rename_map = {}
    for target, cands in CMBS_ALIASES.items():
        for cand in cands:
            if cand in lookup:
                rename_map[lookup[cand]] = target
                break

    df = raw.rename(columns=rename_map).copy()
    missing = [c for c in REQUIRED_CMBS_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"CMBS surveillance extract missing columns: {missing}")

    df["maturity_date"] = pd.to_datetime(df["maturity_date"], errors="coerce").dt.date
    df["loan_balance_usd"] = pd.to_numeric(df["loan_balance_usd"], errors="coerce")
    df["in_place_noi_usd"] = pd.to_numeric(df["in_place_noi_usd"], errors="coerce")
    df["coupon_pct"] = pd.to_numeric(df["coupon_pct"], errors="coerce")
    if df["coupon_pct"].median() > 0.5:
        df["coupon_pct"] = df["coupon_pct"] / 100.0
    df["special_servicing_flag"] = df["special_servicing_flag"].astype(bool)
    df = df.dropna(subset=["cmbs_loan_id", "loan_balance_usd", "in_place_noi_usd", "maturity_date"])

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    pq_path = out / "external_cmbs_maturities.parquet"
    df.to_parquet(pq_path, index=False)
    return {"rows_ingested": len(df), "output_path": str(pq_path)}
