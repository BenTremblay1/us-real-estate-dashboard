"""Phase 2 Vendor Adapter: NCREIF NPI / ODCE / Expanded NPI Ingestion & Desmoothing.

Flexibly parses standard NCREIF quarterly CSV or Excel exports (handling real-world
column naming variants like ``YYYYQ``, ``Quarter``, ``PropertyType``, ``PropType``,
``TotalReturn``, ``Income``, ``Appreciation``, ``MV``, ``CapRate``), enforces
point-in-time release lag (+35 days), normalizes sector taxonomy, and computes
Geltner (1993) desmoothed clearing returns per sector.

Usage:
    python3 pipelines/vendor/ncreif_adapter.py --input data/01_raw/ncreif/npi_quarterly.csv
"""

from __future__ import annotations

import argparse
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

from pere_analytics.quant.desmoothing import geltner_desmooth

NCREIF_SECTOR_MAP: dict[str, str] = {
    "a": "multifamily",
    "apt": "multifamily",
    "apartment": "multifamily",
    "multifamily": "multifamily",
    "residential": "multifamily",
    "i": "industrial",
    "ind": "industrial",
    "industrial": "industrial",
    "warehouse": "industrial",
    "logistics": "industrial",
    "o": "office",
    "off": "office",
    "office": "office",
    "r": "retail",
    "ret": "retail",
    "retail": "retail",
    "ss": "self_storage",
    "self storage": "self_storage",
    "self-storage": "self_storage",
    "self_storage": "self_storage",
    "storage": "self_storage",
    "sh": "senior_living_al_mc",
    "senior housing": "senior_living_al_mc",
    "senior living": "senior_living_al_mc",
    "senior_living_al_mc": "senior_living_al_mc",
    "senior_living_il": "senior_living_il",
    "healthcare": "senior_living_al_mc",
    "mob": "medical_office",
    "medical office": "medical_office",
    "medical_office": "medical_office",
}

COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "quarter_raw": ("period_end_date", "quarter", "yyyyq", "qtr", "date", "period", "as_of_date"),
    "sector_raw": ("sector", "property_type", "propertytype", "proptype", "ptype", "property_sector"),
    "geography": ("cbsa_code", "msa", "division", "region", "market", "geography"),
    "total_return": ("ncreif_reported_return_qtr", "total_return", "totalreturn", "tot_ret", "total_ret", "tr"),
    "income_return": ("income_return", "incomereturn", "inc_ret", "ir"),
    "appreciation_return": ("appreciation_return", "appreciationreturn", "cap_ret", "app_ret", "ar"),
    "cap_rate": ("cap_rate", "caprate", "mv_cap_rate", "going_in_cap", "implied_cap_rate"),
    "noi_growth_yoy": ("noi_growth_yoy", "noi_growth", "ssnoi", "noi_yoy"),
    "market_value": ("market_value", "mv", "ending_mv", "gav_usd"),
}


def parse_quarter_to_date(val: Any) -> date | None:
    """Convert NCREIF quarter encodings ('2025Q3', '20253', '2025-09-30', '9/30/2025') to date."""
    if pd.isna(val):
        return None
    s = str(val).strip().upper()
    m_q = re.match(r"^(\d{4})[- ]?Q([1-4])$", s)
    if m_q:
        yr, q = int(m_q.group(1)), int(m_q.group(2))
        return date(yr, q * 3, {1: 31, 2: 30, 3: 30, 4: 31}[q])
    m_num = re.match(r"^(\d{4})([1-4])$", s)
    if m_num:
        yr, q = int(m_num.group(1)), int(m_num.group(2))
        return date(yr, q * 3, {1: 31, 2: 30, 3: 30, 4: 31}[q])
    dt = pd.to_datetime(s, errors="coerce")
    return None if pd.isna(dt) else dt.date()


def _normalize_pct(series: pd.Series) -> pd.Series:
    """Convert percentage values like 2.15 or '2.15%' to decimals (0.0215) if median |x| > 0.5."""
    cleaned = pd.to_numeric(
        series.astype(str).str.replace("%", "", regex=False).str.replace(",", "", regex=False),
        errors="coerce",
    )
    med = cleaned.abs().median()
    if pd.notna(med) and med > 0.5:
        return cleaned / 100.0
    return cleaned


def _resolve_columns(df: pd.DataFrame) -> dict[str, str]:
    norm_cols = {re.sub(r"[^a-z0-9]+", "_", str(c).strip().lower()).strip("_"): c for c in df.columns}
    mapping: dict[str, str] = {}
    for canonical, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in norm_cols:
                mapping[canonical] = norm_cols[alias]
                break
    return mapping


def ingest_ncreif_file(
    input_path: Path | str,
    output_dir: Path | str = "data/02_staged/vendor",
    release_lag_days: int = 35,
) -> dict[str, Any]:
    """Ingest a real NCREIF NPI/ODCE CSV or Excel file, desmooth per sector, and write Parquet."""
    src = Path(input_path)
    raw = pd.read_excel(src) if src.suffix.lower() in {".xlsx", ".xls"} else pd.read_csv(src)
    col_map = _resolve_columns(raw)

    if "quarter_raw" not in col_map or "sector_raw" not in col_map or "total_return" not in col_map:
        raise ValueError(
            f"NCREIF file missing required period/sector/return columns. Found: {list(raw.columns)}"
        )

    out_df = pd.DataFrame()
    out_df["period_end_date"] = raw[col_map["quarter_raw"]].map(parse_quarter_to_date)
    out_df["available_date"] = out_df["period_end_date"].map(
        lambda d: d + timedelta(days=release_lag_days) if d is not None else None
    )
    out_df["sector"] = (
        raw[col_map["sector_raw"]]
        .astype(str)
        .str.strip()
        .str.lower()
        .map(lambda s: NCREIF_SECTOR_MAP.get(s, s))
    )
    out_df["geography"] = (
        raw[col_map["geography"]].astype(str).str.strip() if "geography" in col_map else "US"
    )
    out_df["ncreif_reported_return_qtr"] = _normalize_pct(raw[col_map["total_return"]])
    if "income_return" in col_map:
        out_df["ncreif_income_return_qtr"] = _normalize_pct(raw[col_map["income_return"]])
    if "appreciation_return" in col_map:
        out_df["ncreif_appreciation_return_qtr"] = _normalize_pct(raw[col_map["appreciation_return"]])
    if "cap_rate" in col_map:
        out_df["ncreif_cap_rate"] = _normalize_pct(raw[col_map["cap_rate"]])
    if "noi_growth_yoy" in col_map:
        out_df["ncreif_noi_growth_yoy"] = _normalize_pct(raw[col_map["noi_growth_yoy"]])
    if "market_value" in col_map:
        out_df["ncreif_market_value_usd"] = pd.to_numeric(raw[col_map["market_value"]], errors="coerce")

    out_df = out_df.dropna(subset=["period_end_date", "sector", "ncreif_reported_return_qtr"]).sort_values(
        ["sector", "geography", "period_end_date"]
    )

    # Compute Geltner desmoothed returns per (sector, geography)
    desmooth_diag: list[dict[str, Any]] = []
    out_df["desmoothed_return_qtr"] = pd.NA
    for (sec, geo), grp in out_df.groupby(["sector", "geography"]):
        if len(grp) >= 4:
            res = geltner_desmooth(grp["ncreif_reported_return_qtr"].tolist())
            out_df.loc[grp.index[1:], "desmoothed_return_qtr"] = res.desmoothed_returns
            desmooth_diag.append(
                {
                    "sector": sec,
                    "geography": geo,
                    "quarters": len(grp),
                    "estimated_alpha": round(res.alpha, 3),
                    "reported_vol_qtr": round(res.reported_volatility, 4),
                    "desmoothed_vol_qtr": round(res.desmoothed_volatility, 4),
                    "volatility_multiplier": round(res.volatility_multiplier, 2),
                }
            )

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pq_path = out_dir / "ncreif_benchmarks.parquet"
    out_df.to_parquet(pq_path, index=False)

    return {
        "rows_ingested": len(out_df),
        "sectors": sorted(out_df["sector"].unique().tolist()),
        "date_range": (str(out_df["period_end_date"].min()), str(out_df["period_end_date"].max())),
        "desmooth_diagnostics": desmooth_diag,
        "output_path": str(pq_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest NCREIF NPI/ODCE CSV/Excel export.")
    parser.add_argument("--input", required=True, help="Path to NCREIF CSV or Excel file.")
    parser.add_argument("--output-dir", default="data/02_staged/vendor")
    args = parser.parse_args()
    summary = ingest_ncreif_file(args.input, args.output_dir)
    print(f"[NCREIF] Ingested {summary['rows_ingested']} rows -> {summary['output_path']}")
    for d in summary["desmooth_diagnostics"]:
        print(
            f"  {d['sector']} ({d['geography']}): alpha={d['estimated_alpha']}, "
            f"vol_mult={d['volatility_multiplier']}x"
        )


if __name__ == "__main__":
    main()
