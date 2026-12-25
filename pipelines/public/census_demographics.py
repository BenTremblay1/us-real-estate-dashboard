"""Phase 1 Public Ingestion: U.S. Census ACS 75+/85+ Senior Cohorts & Metro Demographics.

Pulls free U.S. Census American Community Survey (ACS 1-Year) metro-level total
population, median household income, and 75+ / 85+ senior cohort population across
16 institutional CRE MSAs—powering Senior Living demand waves and Diversified CRE
household-growth models.

Usage:
    PYTHONPATH=src python3 pipelines/public/census_demographics.py
"""

from __future__ import annotations

import json
import urllib.request
from datetime import date
from pathlib import Path
from typing import Any

# 16 institutional CRE target MSAs (OMB CBSA codes)
TARGET_MSAS: dict[str, str] = {
    "35620": "New York-Newark-Jersey City, NY-NJ",
    "31080": "Los Angeles-Long Beach-Anaheim, CA",
    "16980": "Chicago-Naperville-Elgin, IL-IN",
    "19100": "Dallas-Fort Worth-Arlington, TX",
    "26420": "Houston-Pasadena-The Woodlands, TX",
    "12060": "Atlanta-Sandy Springs-Roswell, GA",
    "33100": "Miami-Fort Lauderdale-West Palm Beach, FL",
    "38060": "Phoenix-Mesa-Chandler, AZ",
    "14460": "Boston-Cambridge-Newton, MA-NH",
    "41860": "San Francisco-Oakland-Fremont, CA",
    "42660": "Seattle-Tacoma-Bellevue, WA",
    "19740": "Denver-Aurora-Centennial, CO",
    "12420": "Austin-Round Rock-San Marcos, TX",
    "16740": "Charlotte-Concord-Gastonia, NC-SC",
    "34980": "Nashville-Davidson-Murfreesboro, TN",
    "45300": "Tampa-St. Petersburg-Clearwater, FL",
}

# ACS variables: Total pop, Median HH income, Male 75-79, 80-84, 85+, Female 75-79, 80-84, 85+
ACS_VARS = [
    "NAME",
    "B01001_001E",
    "B19013_001E",
    "B01001_023E",
    "B01001_024E",
    "B01001_025E",
    "B01001_047E",
    "B01001_048E",
    "B01001_049E",
]


def fetch_census_msa_acs(year: int = 2023, timeout: int = 8) -> list[dict[str, Any]]:
    """Fetch live ACS 1-year demographic data across target CRE CBSAs."""
    import os

    cbsa_list = ",".join(TARGET_MSAS.keys())
    vars_str = ",".join(ACS_VARS)
    api_key = os.getenv("CENSUS_API_KEY", "").strip()
    key_param = f"&key={api_key}" if api_key else ""
    url = (
        f"https://api.census.gov/data/{year}/acs/acs1?"
        f"get={vars_str}&for=metropolitan%20statistical%20area/micropolitan%20statistical%20area:{cbsa_list}{key_param}"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "PERE-Analytics/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw_text = resp.read().decode("utf-8")
        if not raw_text.lstrip().startswith("["):
            raise ValueError("Census API requires CENSUS_API_KEY for this query.")
        data = json.loads(raw_text)

    headers = data[0]
    today = date.today().isoformat()
    rows: list[dict[str, Any]] = []
    for raw in data[1:]:
        rec = dict(zip(headers, raw))
        cbsa = rec.get("metropolitan statistical area/micropolitan statistical area", "")
        tot_pop = float(rec.get("B01001_001E") or 0)
        med_inc = float(rec.get("B19013_001E") or 0)
        pop_75_plus = sum(
            float(rec.get(k) or 0)
            for k in (
                "B01001_023E",
                "B01001_024E",
                "B01001_025E",
                "B01001_047E",
                "B01001_048E",
                "B01001_049E",
            )
        )
        pop_85_plus = float(rec.get("B01001_025E") or 0) + float(rec.get("B01001_049E") or 0)
        rows.append(
            {
                "cbsa_code": cbsa,
                "metro_name": TARGET_MSAS.get(cbsa, rec.get("NAME", "")),
                "acs_year": year,
                "total_population": int(tot_pop),
                "median_household_income": int(med_inc),
                "pop_75_plus": int(pop_75_plus),
                "pop_85_plus": int(pop_85_plus),
                "share_75_plus_pct": round(100.0 * pop_75_plus / tot_pop, 2) if tot_pop else 0.0,
                "ingested_date": today,
                "source": "CENSUS_ACS1_LIVE",
            }
        )
    return rows


def _fallback_msa_demographics() -> list[dict[str, Any]]:
    today = date.today().isoformat()
    fallback = [
        ("35620", 19_500_000, 95_000, 1_460_000, 420_000),
        ("31080", 12_800_000, 91_000, 920_000, 265_000),
        ("16980", 9_260_000, 88_000, 665_000, 185_000),
        ("19100", 8_100_000, 86_000, 425_000, 110_000),
        ("26420", 7_510_000, 81_000, 390_000, 98_000),
        ("12060", 6_300_000, 86_000, 355_000, 90_000),
        ("33100", 6_180_000, 74_000, 560_000, 165_000),
        ("38060", 5_070_000, 85_000, 385_000, 102_000),
        ("14460", 4_920_000, 112_000, 380_000, 112_000),
        ("41860", 4_570_000, 128_000, 355_000, 105_000),
        ("42660", 4_040_000, 110_000, 260_000, 72_000),
        ("19740", 3_005_000, 102_000, 185_000, 49_000),
        ("12420", 2_470_000, 99_000, 125_000, 31_000),
        ("16740", 2_805_000, 82_000, 175_000, 45_000),
        ("34980", 2_100_000, 84_000, 128_000, 33_000),
        ("45300", 3_340_000, 72_000, 330_000, 94_000),
    ]
    return [
        {
            "cbsa_code": cbsa,
            "metro_name": TARGET_MSAS[cbsa],
            "acs_year": 2023,
            "total_population": pop,
            "median_household_income": inc,
            "pop_75_plus": p75,
            "pop_85_plus": p85,
            "share_75_plus_pct": round(100.0 * p75 / pop, 2),
            "ingested_date": today,
            "source": "CENSUS_FALLBACK",
        }
        for cbsa, pop, inc, p75, p85 in fallback
    ]


def run_ingestion(data_root: Path | str = "data") -> dict[str, Any]:
    """Ingest live Census ACS 75+/85+ metro demographics into staged storage."""
    mode = "LIVE_CENSUS_ACS"
    try:
        rows = fetch_census_msa_acs(year=2023)
        if not rows:
            raise ValueError("Census API returned 0 rows.")
    except (OSError, ValueError) as exc:
        print(f"[CENSUS] Warning: live Census fetch unavailable ({exc}); using fallback.")
        rows = _fallback_msa_demographics()
        mode = "OFFLINE_FALLBACK"

    out_dir = Path(data_root) / "02_staged" / "public"
    out_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = out_dir / "census_msa_demographics.jsonl"
    with jsonl_path.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")

    try:
        import pandas as pd

        pd.DataFrame(rows).to_parquet(out_dir / "census_msa_demographics.parquet", index=False)
    except (ImportError, OSError) as exc:
        print(f"[CENSUS] Skipping optional Parquet export ({exc})")

    print(f"[CENSUS] Mode={mode} | MSAs={len(rows)} -> {jsonl_path}")
    return {"mode": mode, "records": len(rows), "path": str(jsonl_path)}


if __name__ == "__main__":
    run_ingestion()
