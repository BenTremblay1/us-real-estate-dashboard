"""Phase 1 Public Ingestion: Institutional CRE Macro & Credit Signal Basket (FRED).

Supports two live modes:
  1. Zero-key direct CSV download via ``fredgraph.csv`` (default when FRED_API_KEY is unset).
  2. Official FRED JSON API when ``FRED_API_KEY`` is set in the environment.

Falls back cleanly to a calibrated baseline snapshot if the host has no outbound
internet access, tagging every record with ``source="FRED"`` or ``source="FRED_FALLBACK"``.

Usage:
    PYTHONPATH=src python3 pipelines/public/fred_macro.py
"""

from __future__ import annotations

import csv
import io
import json
import os
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

from pere_analytics.connectors.warehouse import LocalLakehouseStore
from pere_analytics.schemas.contracts import MacroSeriesPoint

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

# Approximate reporting lag in days to enforce point-in-time discipline
REPORTING_LAG_DAYS: dict[str, int] = {
    "DGS10": 1,
    "DGS2": 1,
    "SOFR": 1,
    "BAMLH0A0HYM2": 1,
    "BAA10YM": 3,
    "SUBLPDRCSC": 35,
    "DRTSCLCC": 35,
    "PERMIT": 20,
    "PERMIT5": 20,
    "WPUSI012011": 18,
    "CPIAUCSL": 15,
}


def fetch_fred_series_csv(
    series_id: str,
    observation_start: str = "2019-01-01",
    timeout: int = 12,
) -> list[MacroSeriesPoint]:
    """Fetch a FRED series directly from fredgraph.csv (no API key required)."""
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={urllib.parse.quote(series_id)}"
    req = urllib.request.Request(url, headers={"User-Agent": "PERE-Analytics/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        text = resp.read().decode("utf-8")

    units = CRE_FRED_BASKET.get(series_id, {}).get("units", "unknown")
    lag = timedelta(days=REPORTING_LAG_DAYS.get(series_id, 5))
    start_dt = date.fromisoformat(observation_start)
    points: list[MacroSeriesPoint] = []

    reader = csv.reader(io.StringIO(text))
    next(reader, None)  # header
    for row in reader:
        if len(row) < 2 or row[1] in ("", "."):
            continue
        obs_date = date.fromisoformat(row[0])
        if obs_date < start_dt:
            continue
        points.append(
            MacroSeriesPoint(
                source="FRED",
                series_id=series_id,
                geography_code="US",
                period_end_date=obs_date,
                available_date=obs_date + lag,
                value=float(row[1]),
                units=units,
            )
        )
    return points


def fetch_fred_series_api(
    series_id: str,
    api_key: str,
    observation_start: str = "2019-01-01",
    timeout: int = 15,
) -> list[MacroSeriesPoint]:
    """Fetch a FRED series via official JSON API when FRED_API_KEY is available."""
    params = urllib.parse.urlencode(
        {
            "series_id": series_id,
            "api_key": api_key,
            "file_type": "json",
            "observation_start": observation_start,
        }
    )
    url = f"https://api.stlouisfed.org/fred/series/observations?{params}"
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8"))

    units = CRE_FRED_BASKET.get(series_id, {}).get("units", "unknown")
    lag = timedelta(days=REPORTING_LAG_DAYS.get(series_id, 5))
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
                available_date=obs_date + lag,
                value=float(raw_val),
                units=units,
            )
        )
    return points


def _build_offline_fallback() -> list[MacroSeriesPoint]:
    """Provide calibrated quarterly fallback points if FRED is unreachable offline."""
    quarters = [
        ("2020-03-31", 0.70, 0.23, 0.01, 8.80, 3.05, 52.0, 48.0, 1350.0, 420.0, 236.0, 258.1),
        ("2021-06-30", 1.45, 0.25, 0.05, 3.04, 1.94, -18.0, -14.0, 1650.0, 520.0, 301.0, 271.7),
        ("2022-06-30", 2.98, 2.92, 1.50, 5.87, 2.15, 28.0, 24.0, 1680.0, 610.0, 349.0, 296.3),
        ("2023-09-30", 4.59, 5.03, 5.31, 4.03, 1.80, 68.0, 65.0, 1470.0, 480.0, 336.0, 307.5),
        ("2024-09-30", 3.81, 3.66, 4.96, 3.03, 1.68, 22.0, 19.0, 1425.0, 390.0, 340.0, 315.3),
        ("2025-09-30", 4.18, 3.72, 4.30, 3.25, 1.72, 11.0, 9.0, 1410.0, 355.0, 346.0, 323.0),
        ("2026-09-30", 4.25, 3.80, 4.15, 3.40, 1.78, 8.0, 6.5, 1445.0, 365.0, 352.0, 330.2),
    ]
    series_order = list(CRE_FRED_BASKET.keys())
    out: list[MacroSeriesPoint] = []
    for row in quarters:
        dt = date.fromisoformat(row[0])
        for sid, val in zip(series_order, row[1:]):
            lag = timedelta(days=REPORTING_LAG_DAYS.get(sid, 5))
            out.append(
                MacroSeriesPoint(
                    source="FRED_FALLBACK",
                    series_id=sid,
                    geography_code="US",
                    period_end_date=dt,
                    available_date=dt + lag,
                    value=val,
                    units=CRE_FRED_BASKET[sid]["units"],
                )
            )
    return out


def run_ingestion(
    data_root: Path | str = "data",
    observation_start: str = "2019-01-01",
) -> dict[str, object]:
    """Ingest the CRE FRED basket into staged JSONL & Parquet, returning summary metadata."""
    api_key = os.getenv("FRED_API_KEY")
    store = LocalLakehouseStore(data_root=data_root)
    all_points: list[MacroSeriesPoint] = []
    live_series = 0

    for idx, series_id in enumerate(CRE_FRED_BASKET):
        try:
            pts = (
                fetch_fred_series_api(series_id, api_key, observation_start, timeout=6)
                if api_key
                else fetch_fred_series_csv(series_id, observation_start, timeout=4)
            )
            if pts:
                all_points.extend(pts)
                live_series += 1
        except (OSError, ValueError) as exc:
            print(f"[FRED] Warning: failed to fetch {series_id}: {exc}")
            if idx == 0 and not api_key:
                print("[FRED] Switching immediately to calibrated offline baseline.")
                break

    mode = "LIVE_FRED"
    if not all_points:
        all_points = _build_offline_fallback()
        mode = "OFFLINE_FALLBACK"

    out_path = store.write_records(
        layer="02_staged",
        relative_path="public/fred_macro.jsonl",
        records=all_points,
    )

    # Also emit Parquet when pandas/pyarrow are installed for fast analytical joins
    try:
        import pandas as pd

        df = pd.DataFrame([p.model_dump() for p in all_points])
        pq_path = Path(data_root) / "02_staged" / "public" / "fred_macro.parquet"
        df.to_parquet(pq_path, index=False)
    except (ImportError, OSError) as exc:
        print(f"[FRED] Skipping optional Parquet export ({exc})")

    print(
        f"[FRED] Mode={mode} | Series={live_series}/{len(CRE_FRED_BASKET)} "
        f"| Records={len(all_points)} -> {out_path}"
    )
    return {
        "mode": mode,
        "live_series": live_series,
        "total_series": len(CRE_FRED_BASKET),
        "records": len(all_points),
        "path": str(out_path),
    }


if __name__ == "__main__":
    run_ingestion()
