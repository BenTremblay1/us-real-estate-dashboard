"""Phase 1 Public Ingestion: Institutional CRE Macro & Credit Signal Basket (FRED).

Fetches the high-signal Federal Reserve macro & lending indicators that lead private
commercial real estate cap rates, refinancing stress, and supply pipelines by 2-4 quarters.

Usage:
    export FRED_API_KEY="your_fred_api_key"
    PYTHONPATH=src python3 pipelines/public/fred_macro.py
"""

from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

from pere_analytics.connectors.warehouse import LocalLakehouseStore
from pere_analytics.schemas.contracts import MacroSeriesPoint

# Curated institutional CRE macro & credit basket (high signal, zero fluff)
CRE_FRED_BASKET: dict[str, dict[str, str]] = {
    "DGS10": {"label": "10-Year Treasury Yield", "units": "pct"},
    "DGS2": {"label": "2-Year Treasury Yield", "units": "pct"},
    "SOFR": {"label": "Secured Overnight Financing Rate", "units": "pct"},
    "BAMLH0A0HYM2": {"label": "US High Yield OAS Spread", "units": "pct"},
    "BAA10YM": {"label": "Moody's Baa Corporate Spread over 10Y", "units": "pct"},
    "SUBLPDRCSC": {
        "label": "SLOOS Net % Tightening CRE Construction & Land Loans",
        "units": "net_pct",
    },
    "DRTSCLCC": {
        "label": "SLOOS Net % Tightening CRE Nonfarm Nonresidential Loans",
        "units": "net_pct",
    },
    "PERMIT": {"label": "US Total New Private Housing Permits (SAAR)", "units": "thousands"},
    "PERMIT5": {
        "label": "US 5+ Unit Multifamily Permits (SAAR)",
        "units": "thousands",
    },
    "WPUSI012011": {
        "label": "PPI Construction Materials (Replacement Cost Proxy)",
        "units": "index",
    },
    "CPIAUCSL": {"label": "US CPI All Urban Consumers", "units": "index"},
}


def fetch_fred_series(
    series_id: str,
    api_key: str,
    observation_start: str = "2010-01-01",
) -> list[MacroSeriesPoint]:
    """Fetch a single FRED series and stamp point-in-time metadata."""
    params = urllib.parse.urlencode(
        {
            "series_id": series_id,
            "api_key": api_key,
            "file_type": "json",
            "observation_start": observation_start,
        }
    )
    url = f"https://api.stlouisfed.org/fred/series/observations?{params}"
    with urllib.request.urlopen(url, timeout=30) as resp:
        payload = json.loads(resp.read().decode("utf-8"))

    today = date.today()
    units = CRE_FRED_BASKET.get(series_id, {}).get("units", "unknown")
    points: list[MacroSeriesPoint] = []
    for obs in payload.get("observations", []):
        raw_val = obs.get("value")
        if raw_val in (None, ".", ""):
            continue
        obs_date = date.fromisoformat(obs["date"])
        points.append(
            MacroSeriesPoint(
                source="FRED",
                series_id=series_id,
                geography_code="US",
                period_end_date=obs_date,
                available_date=max(obs_date, today),
                value=float(raw_val),
                units=units,
            )
        )
    return points


def run_ingestion(data_root: Path | str = "data") -> Path:
    """Ingest the full CRE FRED basket into data/02_staged/public/fred_macro.jsonl."""
    api_key = os.getenv("FRED_API_KEY")
    if not api_key:
        raise EnvironmentError(
            "FRED_API_KEY is not set. Request a free key at "
            "https://fred.stlouisfed.org/docs/api/api_key.html"
        )

    store = LocalLakehouseStore(data_root=data_root)
    all_points: list[MacroSeriesPoint] = []
    for series_id in CRE_FRED_BASKET:
        series_points = fetch_fred_series(series_id=series_id, api_key=api_key)
        all_points.extend(series_points)
        print(f"Fetched {len(series_points):>5d} points for {series_id}")

    out_path = store.write_records(
        layer="02_staged",
        relative_path="public/fred_macro.jsonl",
        records=all_points,
    )
    print(f"Wrote {len(all_points)} point-in-time FRED records -> {out_path}")
    return out_path


if __name__ == "__main__":
    run_ingestion()
