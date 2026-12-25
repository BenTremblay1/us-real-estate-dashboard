"""Synthetic $150B AUM Institutional PERE Data Lakehouse Generator.

Generates a deterministic, economically coherent institutional dataset strictly conforming
to ``src/pere_analytics/schemas/contracts.py`` so every predictive model across all 4
pillars trains, backtests, and emits Gold signals today—and seamlessly swaps to live
Snowflake / Yardi / ARGUS / NCREIF / CoStar / CompStak / Moody's tables later.

Embedded real-world institutional dynamics (for authentic out-of-sample learning):
  1. Debt cliffs: 2027-2028 floating-rate maturities + expiring SOFR caps + Office/VA stress.
  2. Senior Living distress lead: CMS agency labor spikes, RN turnover & deficiencies lead
     EBITDAR coverage breaches (<1.15x) by 2 quarters.
  3. NCREIF appraisal lag: True unsmoothed sector returns smoothed via AR(1) (alpha 0.62-0.74)
     while REIT implied cap rates & CompStak concessions reflect clearing prices 2-3Q earlier.
  4. Submarket supply waves: Under-construction overhang & permit collapses drive forward 4Q
     net effective rent inflections across 40 submarkets.
  5. Hierarchical operator alpha: True latent operator skill embedded alongside submarket beta.
  6. Self-Storage ECRI elasticity: Nonlinear move-out hazard sensitive to tenure, climate
     control, gap to competitor street rate, and 3-mile SF/capita supply.
  7. Value-Add CapEx causal uplift: True incremental rent lift separated from submarket beta.
  8. IC underwriting bias: Systematic exit-cap & Yr-2 rent optimism across deal teams.

Usage:
    PYTHONPATH=src python3 pipelines/synthetic/generate_portfolio.py
"""

from __future__ import annotations

import math
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from pere_analytics.schemas.contracts import (
    ArgusValuationSnapshot,
    DebtTranche,
    FinancialPeriod,
    FundStrategy,
    LeaseRecord,
    PropertyMaster,
    PropertySector,
    PublicPrivateBenchmarkPoint,
    SelfStorageFacilityMetrics,
    SeniorLivingFacilityMetrics,
    StorageTenantCohort,
    UnderwritingArchiveRecord,
    VendorSubmarketSnapshot,
)

QUARTERS: list[tuple[str, date]] = [
    (f"{y}Q{q}", date(y, q * 3, {1: 31, 2: 30, 3: 30, 4: 31}[q]))
    for y in range(2020, 2027)
    for q in range(1, 5)
]

METROS: list[dict[str, Any]] = [
    {"cbsa": "35620", "name": "New York", "lat": 40.71, "lon": -74.01, "hazard": 58, "pop75": 0.026, "mob": 94, "rn_wage": 0.052},
    {"cbsa": "31080", "name": "Los Angeles", "lat": 34.05, "lon": -118.24, "hazard": 64, "pop75": 0.031, "mob": 97, "rn_wage": 0.058},
    {"cbsa": "16980", "name": "Chicago", "lat": 41.88, "lon": -87.63, "hazard": 34, "pop75": 0.024, "mob": 92, "rn_wage": 0.044},
    {"cbsa": "19100", "name": "Dallas-FW", "lat": 32.78, "lon": -96.80, "hazard": 62, "pop75": 0.046, "mob": 114, "rn_wage": 0.048},
    {"cbsa": "26420", "name": "Houston", "lat": 29.76, "lon": -95.37, "hazard": 79, "pop75": 0.042, "mob": 111, "rn_wage": 0.046},
    {"cbsa": "12060", "name": "Atlanta", "lat": 33.75, "lon": -84.39, "hazard": 48, "pop75": 0.045, "mob": 112, "rn_wage": 0.049},
    {"cbsa": "33100", "name": "Miami", "lat": 25.76, "lon": -80.19, "hazard": 88, "pop75": 0.038, "mob": 106, "rn_wage": 0.054},
    {"cbsa": "38060", "name": "Phoenix", "lat": 33.45, "lon": -112.07, "hazard": 52, "pop75": 0.052, "mob": 118, "rn_wage": 0.051},
    {"cbsa": "14460", "name": "Boston", "lat": 42.36, "lon": -71.06, "hazard": 42, "pop75": 0.029, "mob": 95, "rn_wage": 0.056},
    {"cbsa": "41860", "name": "San Francisco", "lat": 37.77, "lon": -122.42, "hazard": 68, "pop75": 0.030, "mob": 93, "rn_wage": 0.062},
    {"cbsa": "42660", "name": "Seattle", "lat": 47.61, "lon": -122.33, "hazard": 45, "pop75": 0.037, "mob": 105, "rn_wage": 0.055},
    {"cbsa": "19740", "name": "Denver", "lat": 39.74, "lon": -104.99, "hazard": 46, "pop75": 0.043, "mob": 110, "rn_wage": 0.049},
    {"cbsa": "12420", "name": "Austin", "lat": 30.27, "lon": -97.74, "hazard": 55, "pop75": 0.051, "mob": 122, "rn_wage": 0.047},
    {"cbsa": "16740", "name": "Charlotte", "lat": 35.23, "lon": -80.84, "hazard": 44, "pop75": 0.048, "mob": 116, "rn_wage": 0.045},
    {"cbsa": "34980", "name": "Nashville", "lat": 36.16, "lon": -86.78, "hazard": 47, "pop75": 0.044, "mob": 115, "rn_wage": 0.046},
    {"cbsa": "45300", "name": "Tampa", "lat": 27.95, "lon": -82.46, "hazard": 84, "pop75": 0.047, "mob": 113, "rn_wage": 0.050},
]

OPERATORS: list[dict[str, Any]] = [
    {"id": "OP-01", "name": "Meridian Core Property Mgmt", "type": "diversified", "true_alpha_qtr": 0.0045},
    {"id": "OP-02", "name": "Keystone Industrial Partners", "type": "diversified", "true_alpha_qtr": 0.0062},
    {"id": "OP-03", "name": "Vanguard Urban Living", "type": "diversified", "true_alpha_qtr": -0.0038},
    {"id": "OP-04", "name": "Summit Commercial Operations", "type": "diversified", "true_alpha_qtr": -0.0055},
    {"id": "OP-05", "name": "HarborPoint Retail Services", "type": "diversified", "true_alpha_qtr": 0.0022},
    {"id": "OP-06", "name": "Apex Logistics Management", "type": "diversified", "true_alpha_qtr": 0.0030},
    {"id": "OP-07", "name": "VaultEdge Self-Storage Ops", "type": "storage", "true_alpha_qtr": 0.0075},
    {"id": "OP-08", "name": "MetroBox Storage Partners", "type": "storage", "true_alpha_qtr": -0.0028},
    {"id": "OP-09", "name": "SilverCrest Senior Communities", "type": "healthcare", "true_alpha_qtr": 0.0068},
    {"id": "OP-10", "name": "CareBridge Living Partners", "type": "healthcare", "true_alpha_qtr": -0.0085},
    {"id": "OP-11", "name": "Beacon Health & Memory Care", "type": "healthcare", "true_alpha_qtr": 0.0032},
    {"id": "OP-12", "name": "Alderwood Clinical Operators", "type": "healthcare", "true_alpha_qtr": -0.0064},
]

FUNDS: list[dict[str, Any]] = [
    {"id": "FUND-CORE-ODCE", "strategy": FundStrategy.CORE, "target_gav_b": 52.0, "n_assets": 48},
    {"id": "FUND-CORE-PLUS-IV", "strategy": FundStrategy.CORE_PLUS, "target_gav_b": 31.0, "n_assets": 34},
    {"id": "FUND-VALUE-ADD-VI", "strategy": FundStrategy.VALUE_ADD, "target_gav_b": 24.0, "n_assets": 28},
    {"id": "FUND-OPPORTUNISTIC-III", "strategy": FundStrategy.OPPORTUNISTIC, "target_gav_b": 11.0, "n_assets": 14},
    {"id": "FUND-ALT-STORAGE-II", "strategy": FundStrategy.ALT_SELF_STORAGE, "target_gav_b": 16.0, "n_assets": 28},
    {"id": "FUND-ALT-HEALTHCARE-II", "strategy": FundStrategy.ALT_HEALTHCARE_SENIOR, "target_gav_b": 16.0, "n_assets": 32},
]

DEAL_TEAMS = ["East Coast Core", "Sunbelt Value-Add", "West Coast Logistics", "Alternatives Specialty"]

BASE_SECTOR_CAPS: dict[PropertySector, float] = {
    PropertySector.MULTIFAMILY: 0.0525,
    PropertySector.INDUSTRIAL: 0.0510,
    PropertySector.OFFICE: 0.0725,
    PropertySector.RETAIL: 0.0620,
    PropertySector.SELF_STORAGE: 0.0550,
    PropertySector.SENIOR_LIVING_IL: 0.0610,
    PropertySector.SENIOR_LIVING_AL_MC: 0.0685,
    PropertySector.SKILLED_NURSING: 0.0825,
    PropertySector.MEDICAL_OFFICE: 0.0595,
}


def _macro_quarter_path() -> pd.DataFrame:
    """Calibrated macro backdrop 2020Q1-2026Q4 aligned with post-2020 CRE regimes."""
    # (10Y %, SOFR %, SLOOS CRE net tightening %, construction PPI YoY)
    vals = [
        (0.85, 0.25, 48.0, 0.02), (0.68, 0.05, 64.0, 0.01), (0.65, 0.08, 68.0, 0.04), (0.90, 0.09, 50.0, 0.07),
        (1.42, 0.05, 18.0, 0.14), (1.50, 0.05, -14.0, 0.22), (1.40, 0.05, -20.0, 0.24), (1.52, 0.05, -15.0, 0.20),
        (2.15, 0.30, 5.0, 0.18), (2.95, 1.45, 28.0, 0.15), (3.55, 2.95, 52.0, 0.10), (3.85, 4.15, 62.0, 0.05),
        (3.60, 4.75, 69.0, 0.01), (3.82, 5.08, 71.0, -0.01), (4.55, 5.31, 67.0, -0.01), (4.02, 5.33, 55.0, 0.00),
        (4.20, 5.32, 42.0, 0.01), (4.35, 5.33, 30.0, 0.02), (3.82, 4.95, 21.0, 0.02), (4.38, 4.55, 18.0, 0.02),
        (4.25, 4.35, 14.0, 0.02), (4.18, 4.25, 11.0, 0.03), (4.12, 4.10, 9.0, 0.03), (4.20, 4.05, 7.0, 0.03),
        (4.15, 3.95, 6.0, 0.03), (4.10, 3.85, 5.0, 0.03), (4.08, 3.80, 4.0, 0.03), (4.05, 3.75, 3.5, 0.03),
    ]
    rows = []
    for (q_label, q_dt), (t10, sofr, sloos, ppi) in zip(QUARTERS, vals):
        rows.append(
            {
                "quarter": q_label,
                "period_end_date": q_dt,
                "treasury_10y_pct": t10,
                "sofr_pct": sofr,
                "sloos_cre_pct": sloos,
                "construction_ppi_yoy": ppi,
            }
        )
    return pd.DataFrame(rows)


def generate_all(output_dir: Path | str = "data/02_staged/synthetic", seed: int = 42) -> dict[str, int]:
    """Generate the complete $150B synthetic PERE lakehouse and write validated Parquet tables."""
    rng = np.random.default_rng(seed)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    macro_df = _macro_quarter_path()

    # 1. Build 40 Submarkets across 16 MSAs and core + alt sectors
    submarket_defs: list[dict[str, Any]] = []
    sector_cycle = [
        PropertySector.MULTIFAMILY,
        PropertySector.INDUSTRIAL,
        PropertySector.OFFICE,
        PropertySector.RETAIL,
        PropertySector.SELF_STORAGE,
        PropertySector.SENIOR_LIVING_AL_MC,
        PropertySector.SENIOR_LIVING_IL,
        PropertySector.MEDICAL_OFFICE,
    ]
    sub_idx = 1
    for m_i, metro in enumerate(METROS):
        for k in range(3 if m_i < 8 else 2):
            sec = sector_cycle[(m_i * 3 + k) % len(sector_cycle)]
            # Differentiate Sunbelt oversupply wave vs coastal supply-constrained markets
            is_sunbelt = metro["name"] in {"Austin", "Phoenix", "Dallas-FW", "Atlanta", "Charlotte", "Nashville", "Tampa", "Houston"}
            submarket_defs.append(
                {
                    "submarket_id": f"SUB-{sub_idx:03d}",
                    "cbsa_code": metro["cbsa"],
                    "metro_name": metro["name"],
                    "submarket_name": f"{metro['name']} {'Core' if k == 0 else ('Growth Corridor' if k == 1 else 'Suburban Ring')}",
                    "sector": sec,
                    "is_sunbelt": is_sunbelt,
                    "pop75_cagr": metro["pop75"],
                    "mobility": metro["mob"],
                    "base_supply": 0.055 if (is_sunbelt and sec in {PropertySector.MULTIFAMILY, PropertySector.INDUSTRIAL}) else 0.024,
                    "supply_phase_shift": float(rng.uniform(-0.8, 0.8)),
                }
            )
            sub_idx += 1

    # 2. Generate Vendor Submarket Panel (40 submarkets x 28 quarters) with true distributed-lag rent dynamics
    submarket_rows: list[dict[str, Any]] = []
    submarket_rent_lookup: dict[tuple[str, int], float] = {}
    for sm in submarket_defs:
        sec = sm["sector"]
        uc_series = []
        perm_series = []
        job_series = []
        conc_series = []
        eff_rent_series = []
        for t in range(len(QUARTERS)):
            # Supply wave peaks around 2023-2024 (t=13..18), then collapses in 2025-2026!
            wave = math.exp(-0.5 * ((t - 15.0 - sm["supply_phase_shift"]) / 4.2) ** 2)
            uc = max(0.004, sm["base_supply"] * (0.45 + 1.35 * wave) + float(rng.normal(0, 0.004)))
            # Permits lead under-construction by ~4 quarters -> collapse around t=12..18, trough t=20..24
            perm_yoy = (
                0.28 * math.sin((t - 2) / 3.8)
                - 0.35 * math.exp(-0.5 * ((t - 16.0) / 3.5) ** 2)
                + (0.06 if sm["is_sunbelt"] else -0.02)
                + float(rng.normal(0, 0.05))
            )
            jobs = (
                (-0.04 if t in (0, 1) else 0.028 if t < 11 else 0.016)
                + (0.011 if sm["is_sunbelt"] else -0.003)
                + (0.014 if sec in {PropertySector.SENIOR_LIVING_AL_MC, PropertySector.SENIOR_LIVING_IL, PropertySector.MEDICAL_OFFICE} else 0.0)
                + float(rng.normal(0, 0.004))
            )
            uc_lag4 = uc_series[t - 4] if t >= 4 else uc
            uc_lag2 = uc_series[t - 2] if t >= 2 else uc
            perm_lag4 = perm_series[t - 4] if t >= 4 else perm_yoy
            sec_structural = {
                PropertySector.OFFICE: -0.028,
                PropertySector.INDUSTRIAL: 0.018,
                PropertySector.MULTIFAMILY: 0.008,
                PropertySector.RETAIL: 0.009,
                PropertySector.SELF_STORAGE: 0.014,
                PropertySector.SENIOR_LIVING_AL_MC: 0.024,
                PropertySector.SENIOR_LIVING_IL: 0.020,
                PropertySector.MEDICAL_OFFICE: 0.012,
            }.get(sec, 0.006)
            # Realistic 4Q supply-delivery lag: high UC & permits 4Q ago depress effective rents today;
            # permit collapses 4Q ago drive supply-starved rent re-acceleration today!
            eff_rent = (
                0.018
                + sec_structural
                + 0.95 * jobs
                - 1.15 * (uc_lag4 - 0.030)
                - 0.055 * perm_lag4
                + float(rng.normal(0, 0.006))
            )
            conc = max(0.0, 0.65 + 14.0 * max(0.0, uc_lag2 - 0.032) - 8.0 * min(0.03, eff_rent) + float(rng.normal(0, 0.12)))
            ask_rent = eff_rent + 0.006 * max(0.0, conc - 0.8)
            vac = float(
                np.clip(
                    (0.145 if sec == PropertySector.OFFICE else 0.068)
                    + 0.85 * (uc_lag2 - 0.03)
                    - 0.55 * jobs
                    + float(rng.normal(0, 0.006)),
                    0.025,
                    0.29,
                )
            )
            t10 = float(macro_df.loc[t, "treasury_10y_pct"]) / 100.0
            cap = float(np.clip(BASE_SECTOR_CAPS[sec] + 0.42 * (t10 - 0.035) + (0.008 if sec == PropertySector.OFFICE and t > 10 else 0.0), 0.038, 0.105))

            uc_series.append(uc)
            perm_series.append(perm_yoy)
            job_series.append(jobs)
            conc_series.append(conc)
            eff_rent_series.append(eff_rent)
            submarket_rent_lookup[(sm["submarket_id"], t)] = eff_rent

            _, q_dt = QUARTERS[t]
            rec = VendorSubmarketSnapshot(
                period_end_date=q_dt,
                available_date=q_dt + timedelta(days=30),
                submarket_id=sm["submarket_id"],
                cbsa_code=sm["cbsa_code"],
                metro_name=sm["metro_name"],
                submarket_name=sm["submarket_name"],
                sector=sec,
                under_construction_pct=round(uc, 4),
                deliveries_pct_4q=round(max(0.003, uc_lag2 * 0.88), 4),
                permits_yoy_pct=round(perm_yoy, 4),
                asking_rent_growth_yoy=round(ask_rent, 4),
                effective_rent_growth_yoy=round(eff_rent, 4),
                concession_months=round(conc, 2),
                vacancy_rate=round(vac, 4),
                market_cap_rate=round(cap, 4),
                qcew_sector_job_growth_yoy=round(jobs, 4),
                senior_pop_75plus_cagr=round(sm["pop75_cagr"], 4),
                housing_mobility_index=round(sm["mobility"] + float(rng.normal(0, 2.5)), 1),
            )
            submarket_rows.append(rec.model_dump())

    # 3. Generate Public-Private Benchmarks (NCREIF smoothed vs. Public REIT leading signals)
    bench_sectors = [
        (PropertySector.MULTIFAMILY, 0.66, 0.017),
        (PropertySector.INDUSTRIAL, 0.64, 0.023),
        (PropertySector.OFFICE, 0.74, -0.012),
        (PropertySector.RETAIL, 0.68, 0.014),
        (PropertySector.SELF_STORAGE, 0.62, 0.022),
        (PropertySector.SENIOR_LIVING_AL_MC, 0.69, 0.020),
    ]
    benchmark_rows: list[dict[str, Any]] = []
    sector_true_ret_lookup: dict[tuple[PropertySector, int], float] = {}
    sector_ncreif_lookup: dict[tuple[PropertySector, int], float] = {}
    for sec, alpha, drift in bench_sectors:
        true_rets: list[float] = []
        for t in range(len(QUARTERS)):
            t10 = float(macro_df.loc[t, "treasury_10y_pct"])
            sloos = float(macro_df.loc[t, "sloos_cre_pct"])
            t10_chg = (t10 - float(macro_df.loc[t - 1, "treasury_10y_pct"])) if t > 0 else 0.0
            # True clearing return drops fast during 2022-2023 rate shock, recovers in 2025-2026
            r_true = (
                drift
                - 0.042 * t10_chg
                - 0.00045 * max(0.0, sloos - 25.0)
                + (0.018 if (sec == PropertySector.SENIOR_LIVING_AL_MC and t >= 18) else 0.0)
                + (-0.025 if (sec == PropertySector.OFFICE and 9 <= t <= 20) else 0.0)
                + float(rng.normal(0, 0.014))
            )
            true_rets.append(r_true)
            sector_true_ret_lookup[(sec, t)] = r_true

        # Appraiser smoothing AR(1): r_rep[t] = (1-alpha)*r_true[t] + alpha*r_rep[t-1]
        rep_rets = [true_rets[0]]
        for t in range(1, len(QUARTERS)):
            rep_rets.append((1.0 - alpha) * true_rets[t] + alpha * rep_rets[t - 1])

        for t, (_, q_dt) in enumerate(QUARTERS):
            sector_ncreif_lookup[(sec, t)] = rep_rets[t]
            t10 = float(macro_df.loc[t, "treasury_10y_pct"])
            sloos = float(macro_df.loc[t, "sloos_cre_pct"])
            # REITs lead by 1-2 quarters!
            lead_true = true_rets[min(len(QUARTERS) - 1, t + 1)]
            reit_ret = 1.65 * lead_true + float(rng.normal(0, 0.025))
            reit_cap = float(np.clip(BASE_SECTOR_CAPS[sec] + 0.0055 * (t10 - 3.5) - 0.18 * lead_true, 0.038, 0.11))
            reit_ssnoi = float(drift * 2.2 + 0.55 * lead_true + float(rng.normal(0, 0.008)))
            conc_idx = float(np.clip(100.0 - 450.0 * lead_true + 0.35 * sloos + float(rng.normal(0, 3.0)), 65.0, 165.0))
            repl_disc = float(np.clip(-0.04 + 0.40 * (reit_cap - BASE_SECTOR_CAPS[sec]) * 10 + (0.14 if sec == PropertySector.SENIOR_LIVING_AL_MC else 0.0), -0.20, 0.35))
            rec = PublicPrivateBenchmarkPoint(
                period_end_date=q_dt,
                available_date=q_dt + timedelta(days=35),
                sector=sec,
                ncreif_reported_return_qtr=round(rep_rets[t], 5),
                reit_implied_cap_rate=round(reit_cap, 4),
                reit_total_return_qtr=round(reit_ret, 5),
                reit_ssnoi_growth_yoy=round(reit_ssnoi, 4),
                compstak_concession_index=round(conc_idx, 1),
                treasury_10y_pct=t10,
                cre_sloos_tightening_net_pct=sloos,
                discount_to_replacement_cost_pct=round(repl_disc, 4),
            )
            benchmark_rows.append(rec.model_dump())

    # 4. Generate 184 Properties across 6 Funds totaling ~$150B GAV
    properties: list[dict[str, Any]] = []
    prop_meta_by_id: dict[str, dict[str, Any]] = {}
    div_sectors = [PropertySector.MULTIFAMILY, PropertySector.INDUSTRIAL, PropertySector.OFFICE, PropertySector.RETAIL]
    hc_sectors = [PropertySector.SENIOR_LIVING_AL_MC, PropertySector.SENIOR_LIVING_IL, PropertySector.SKILLED_NURSING, PropertySector.MEDICAL_OFFICE]

    submarkets_by_sector: dict[PropertySector, list[dict[str, Any]]] = {}
    for sm in submarket_defs:
        submarkets_by_sector.setdefault(sm["sector"], []).append(sm)

    p_counter = 1
    for fund in FUNDS:
        n_a = fund["n_assets"]
        raw_weights = rng.lognormal(mean=0.0, sigma=0.45, size=n_a)
        gavs = (raw_weights / raw_weights.sum()) * (fund["target_gav_b"] * 1e9)
        for i in range(n_a):
            if fund["strategy"] == FundStrategy.ALT_SELF_STORAGE:
                sec = PropertySector.SELF_STORAGE
                op = OPERATORS[6 if i % 2 == 0 else 7]
            elif fund["strategy"] == FundStrategy.ALT_HEALTHCARE_SENIOR:
                sec = hc_sectors[i % len(hc_sectors)]
                op = OPERATORS[8 + (i % 4)]
            else:
                sec = div_sectors[i % len(div_sectors)]
                op = OPERATORS[i % 6]

            # Match to a submarket
            cand_subs = submarkets_by_sector.get(sec) or submarket_defs
            sm = cand_subs[i % len(cand_subs)]
            metro = next(m for m in METROS if m["cbsa"] == sm["cbsa_code"])
            gav = round(float(gavs[i]), -5)
            pid = f"PROP-{p_counter:04d}"
            p_counter += 1

            prefix = {
                PropertySector.MULTIFAMILY: "Residences",
                PropertySector.INDUSTRIAL: "Logistics Hub",
                PropertySector.OFFICE: "Tower",
                PropertySector.RETAIL: "Commons",
                PropertySector.SELF_STORAGE: "Storage Portfolio",
                PropertySector.SENIOR_LIVING_IL: "Senior Living",
                PropertySector.SENIOR_LIVING_AL_MC: "Memory & Assisted Care",
                PropertySector.SKILLED_NURSING: "Clinical Care Center",
                PropertySector.MEDICAL_OFFICE: "Medical Plaza",
            }[sec]

            prop = PropertyMaster(
                property_master_id=pid,
                property_name=f"{metro['name']} {prefix} #{i + 1:02d}",
                fund_id=fund["id"],
                fund_strategy=fund["strategy"],
                sector=sec,
                metro_name=metro["name"],
                cbsa_code=metro["cbsa"],
                submarket_id=sm["submarket_id"],
                latitude=round(metro["lat"] + float(rng.uniform(-0.18, 0.18)), 4),
                longitude=round(metro["lon"] + float(rng.uniform(-0.18, 0.18)), 4),
                year_built=int(rng.integers(1988, 2023)),
                asset_class="A" if fund["strategy"] in {FundStrategy.CORE, FundStrategy.ALT_SELF_STORAGE} else ("B" if i % 3 else "A"),
                gav_usd=gav,
                net_rentable_sqft=round(gav / float(rng.uniform(240, 520)), 0),
                units_or_beds=int(rng.integers(120, 650)) if sec in {PropertySector.MULTIFAMILY, PropertySector.SENIOR_LIVING_IL, PropertySector.SENIOR_LIVING_AL_MC, PropertySector.SKILLED_NURSING} else None,
                operator_id=op["id"],
                operator_name=op["name"],
                costar_property_id=f"CS-{100000 + p_counter}",
                cms_ccn=f"{int(metro['cbsa'][:2]):02d}{5000 + p_counter}" if sec in {PropertySector.SENIOR_LIVING_AL_MC, PropertySector.SKILLED_NURSING} else None,
                fema_hazard_score=round(float(np.clip(metro["hazard"] + rng.normal(0, 10), 10, 98)), 1),
            )
            p_dict = prop.model_dump()
            properties.append(p_dict)
            prop_meta_by_id[pid] = {
                **p_dict,
                "true_op_alpha": op["true_alpha_qtr"],
                "true_asset_alpha": float(rng.normal(0.0, 0.0038)),
                "metro_rn_wage": metro["rn_wage"],
                "metro_mobility": metro["mob"],
                "is_va_renovated": bool(fund["strategy"] == FundStrategy.VALUE_ADD and (i % 2 == 0)),
                "reno_start_t": int(rng.integers(12, 20)),
                "true_reno_lift": float(rng.uniform(0.03, 0.14)) if (i % 3 != 0) else float(rng.uniform(-0.01, 0.025)),
            }

    # 5. Generate Quarterly Financials, ARGUS Valuations, Debt Tranches, Senior Living, Self-Storage, Leases, Underwriting Archive
    fin_rows: list[dict[str, Any]] = []
    argus_rows: list[dict[str, Any]] = []
    debt_rows: list[dict[str, Any]] = []
    senior_rows: list[dict[str, Any]] = []
    storage_rows: list[dict[str, Any]] = []
    storage_cohort_rows: list[dict[str, Any]] = []
    lease_rows: list[dict[str, Any]] = []
    uw_rows: list[dict[str, Any]] = []

    for idx_p, p in enumerate(properties):
        pid = p["property_master_id"]
        meta = prop_meta_by_id[pid]
        sec = PropertySector(p["sector"])
        base_cap = BASE_SECTOR_CAPS[sec]
        base_annual_noi = p["gav_usd"] * base_cap
        q_noi = base_annual_noi / 4.0
        insurance_shock_asset = (p["fema_hazard_score"] > 72.0) or (idx_p % 17 == 0)

        # Senior living latent operator distress track
        is_distressed_hc = (
            sec in {PropertySector.SENIOR_LIVING_AL_MC, PropertySector.SENIOR_LIVING_IL, PropertySector.SKILLED_NURSING}
            and (p["operator_id"] in {"OP-10", "OP-12"} or idx_p % 11 == 0)
        )
        distress_onset_t = int(rng.integers(14, 24)) if is_distressed_hc else 99

        agency_hist: list[float] = []
        defic_hist: list[int] = []
        rn_turn_hist: list[float] = []
        occ = 0.92 if sec != PropertySector.OFFICE else 0.87

        prev_appraised = p["gav_usd"]
        for t, (_, q_dt) in enumerate(QUARTERS):
            sm_rent = submarket_rent_lookup.get((p["submarket_id"], t), 0.015)
            # Quarterly NOI growth = submarket beta + operator alpha + asset alpha + renovation treatment
            reno_active = meta["is_va_renovated"] and (t >= meta["reno_start_t"])
            reno_q_lift = (
                (meta["true_reno_lift"] * 0.55)
                if (meta["is_va_renovated"] and meta["reno_start_t"] + 1 <= t <= meta["reno_start_t"] + 2)
                else 0.0
            )
            q_growth = (
                0.24 * sm_rent
                + meta["true_op_alpha"]
                + meta["true_asset_alpha"]
                + reno_q_lift
                + float(rng.normal(0, 0.008))
            )
            if is_distressed_hc and t >= distress_onset_t + 2:
                q_growth -= 0.032  # EBITDAR falls 2 quarters AFTER CMS staffing/agency warning!

            q_noi = max(q_noi * (1.0 + q_growth), base_annual_noi * 0.08)
            occ = float(np.clip(occ + 0.15 * q_growth + float(rng.normal(0, 0.006)), 0.62, 0.985))

            egi = q_noi / (0.64 if sec != PropertySector.SENIOR_LIVING_AL_MC else 0.34)
            gpr = egi / max(0.65, occ)
            conc_vac = max(0.0, gpr - egi)
            total_opex = max(0.0, egi - q_noi)
            ins_mult = (1.0 + (0.045 if insurance_shock_asset else 0.012) * max(0, t - 10))
            opex_ins = total_opex * 0.12 * ins_mult
            opex_tax = total_opex * 0.28 * (1.0 + 0.009 * t)
            opex_pay = total_opex * (0.42 if sec in hc_sectors else 0.22)
            opex_oth = max(0.0, total_opex - opex_ins - opex_tax - opex_pay)
            # Adjust NOI when insurance blows out
            if insurance_shock_asset and t > 14:
                q_noi_adj = max(q_noi - (opex_ins - total_opex * 0.12), base_annual_noi * 0.06)
            else:
                q_noi_adj = q_noi

            budget_noi = q_noi * (1.0 + (0.025 if sec == PropertySector.OFFICE else 0.005) + float(rng.normal(0, 0.015)))
            capex = (p["gav_usd"] * 0.018) if (meta["is_va_renovated"] and meta["reno_start_t"] <= t <= meta["reno_start_t"] + 1) else (q_noi * 0.06)

            fin = FinancialPeriod(
                period_end_date=q_dt,
                available_date=q_dt + timedelta(days=25),
                property_master_id=pid,
                gross_potential_revenue=round(gpr, 2),
                concessions_and_vacancy=round(conc_vac, 2),
                effective_gross_income=round(egi, 2),
                opex_insurance=round(opex_ins, 2),
                opex_property_tax=round(opex_tax, 2),
                opex_payroll_and_agency=round(opex_pay, 2),
                opex_other=round(opex_oth, 2),
                noi_actual=round(q_noi_adj, 2),
                noi_budget=round(budget_noi, 2),
                noi_underwritten=round(base_annual_noi / 4.0 * ((1.032) ** (t / 4.0)), 2),
                capex_spent=round(capex, 2),
                occupancy_rate=round(occ, 4),
                renovated_flag=reno_active,
            )
            fin_rows.append(fin.model_dump())

            # ARGUS Appraisal snapshot (lagged smoothing on capital appreciation = total return - quarterly income yield)
            ncreif_r = sector_ncreif_lookup.get((sec, t), 0.01)
            q_income_yield = base_cap / 4.0
            ncreif_apprec = ncreif_r - q_income_yield
            prev_appraised = max(
                prev_appraised * (1.0 + ncreif_apprec + 0.55 * meta["true_op_alpha"] + 0.35 * meta["true_asset_alpha"]),
                p["gav_usd"] * 0.45,
            )
            t10 = float(macro_df.loc[t, "treasury_10y_pct"]) / 100.0
            exit_cap_argus = float(np.clip(base_cap + 0.003 + 0.18 * (t10 - 0.035), 0.042, 0.10))
            argus = ArgusValuationSnapshot(
                period_end_date=q_dt,
                available_date=q_dt + timedelta(days=35),
                property_master_id=pid,
                appraised_value=round(prev_appraised, 2),
                going_in_cap_rate=round(float(np.clip((q_noi_adj * 4.0) / prev_appraised, 0.03, 0.14)), 4),
                exit_cap_rate=round(exit_cap_argus, 4),
                discount_rate=round(exit_cap_argus + 0.0175, 4),
                assumed_market_rent_growth_yr1=round(0.035 if sec != PropertySector.OFFICE else 0.022, 4),
                assumed_opex_growth_yr1=0.030,
                assumed_renewal_prob=0.68 if sec != PropertySector.OFFICE else 0.62,
                assumed_downtime_months=6.0 if sec != PropertySector.OFFICE else 9.0,
            )
            argus_rows.append(argus.model_dump())

            # Senior Living Telemetry (CMS staffing spikes precede EBITDAR breach by 2Q!)
            if sec in {PropertySector.SENIOR_LIVING_AL_MC, PropertySector.SENIOR_LIVING_IL, PropertySector.SKILLED_NURSING}:
                pre_stress = is_distressed_hc and (t >= distress_onset_t)
                agency_pct = float(np.clip((0.17 if pre_stress else 0.055) + (0.025 if p["operator_id"] == "OP-10" else 0.0) + rng.normal(0, 0.022), 0.01, 0.42))
                rn_turn = float(np.clip((0.64 if pre_stress else 0.36) + rng.normal(0, 0.06), 0.14, 0.95))
                defic = int(np.clip((9 if pre_stress else 3) + rng.integers(-1, 4), 0, 22))
                stars = int(np.clip(2 if pre_stress else (4 if p["operator_id"] == "OP-09" else 3) + int(rng.choice([-1, 0, 1])), 1, 5))
                agency_hist.append(agency_pct)
                defic_hist.append(defic)
                rn_turn_hist.append(rn_turn)

                # EBITDAR coverage responds with a 2-quarter lag to staffing/agency deterioration!
                lag_agency = agency_hist[t - 2] if t >= 2 else agency_pct
                lag_defic = defic_hist[t - 2] if t >= 2 else defic
                lag_turn = rn_turn_hist[t - 2] if t >= 2 else rn_turn
                cov = float(
                    np.clip(
                        1.58
                        - 2.45 * lag_agency
                        - 0.028 * lag_defic
                        - 0.42 * (lag_turn - 0.35)
                        + 35.0 * meta["true_op_alpha"]
                        + rng.normal(0, 0.07),
                        0.68,
                        2.35,
                    )
                )
                ebitdar_margin = float(np.clip(0.32 - 0.52 * lag_agency + 8.0 * meta["true_op_alpha"] + rng.normal(0, 0.018), 0.08, 0.46))
                care_capture = float(np.clip((0.76 if p["operator_id"] in {"OP-10", "OP-12"} else 0.91) + rng.normal(0, 0.03), 0.60, 0.99))
                revpor = float(np.clip((6800 if sec == PropertySector.SENIOR_LIVING_AL_MC else 5200) * (1.0 + 0.011 * t) + rng.normal(0, 180), 3800, 10500))
                sl = SeniorLivingFacilityMetrics(
                    period_end_date=q_dt,
                    available_date=q_dt + timedelta(days=28),
                    property_master_id=pid,
                    operator_id=p["operator_id"],
                    operator_name=p["operator_name"],
                    census_occupancy=round(float(np.clip(occ - (0.06 if cov < 1.15 else 0.0), 0.65, 0.98)), 4),
                    revpor_monthly=round(revpor, 2),
                    care_fee_capture_pct=round(care_capture, 4),
                    ebitdar_margin=round(ebitdar_margin, 4),
                    ebitdar_coverage_ratio=round(cov, 3),
                    agency_labor_pct_of_payroll=round(agency_pct, 4),
                    rn_turnover_annualized=round(rn_turn, 4),
                    local_rn_wage_yoy_pct=round(meta["metro_rn_wage"] + float(rng.normal(0, 0.007)), 4),
                    cms_overall_star_rating=stars,
                    cms_deficiency_count_12m=defic,
                )
                senior_rows.append(sl.model_dump())

            # Self-Storage Facility Metrics + Causal ECRI Unit Cohorts (last 12 quarters)
            if sec == PropertySector.SELF_STORAGE:
                sf_cap = round(float(np.clip(6.2 + (2.4 if idx_p % 3 == 0 else -0.8) + rng.normal(0, 0.6), 3.8, 12.2)), 2)
                street = round(float(np.clip(1.85 + 0.025 * t + rng.normal(0, 0.08), 1.35, 3.20)), 2)
                in_place = round(street * float(rng.uniform(1.04, 1.24)), 2)
                ss = SelfStorageFacilityMetrics(
                    period_end_date=q_dt,
                    available_date=q_dt + timedelta(days=10),
                    property_master_id=pid,
                    physical_occupancy=round(occ, 4),
                    economic_occupancy=round(max(0.60, occ - float(rng.uniform(0.03, 0.07))), 4),
                    avg_in_place_rate_psf=in_place,
                    avg_street_rate_psf=street,
                    ecri_notices_sent=int(rng.integers(120, 420)),
                    ecri_avg_increase_pct=round(float(rng.uniform(0.06, 0.14)), 4),
                    move_ins=int(rng.integers(75, 190)),
                    move_outs=int(rng.integers(70, 185)),
                    trade_area_3mi_sf_per_capita=sf_cap,
                )
                storage_rows.append(ss.model_dump())

                if t >= 16:  # 12 quarters of rich causal ECRI elasticity panel
                    cohorts = [
                        ("small_5x5", False, 6, 110, 88.0),
                        ("small_5x5", True, 20, 95, 118.0),
                        ("medium_10x10", False, 10, 140, 155.0),
                        ("medium_10x10", True, 28, 165, 205.0),
                        ("large_10x20", False, 14, 85, 255.0),
                        ("large_10x20", True, 34, 70, 315.0),
                    ]
                    for c_i, (band, clim, ten, cnt, base_r) in enumerate(cohorts):
                        street_m = base_r * float(rng.uniform(0.92, 1.08))
                        comp_m = street_m * float(rng.uniform(0.92, 1.07))
                        in_pl = street_m * float(rng.uniform(0.96, 1.26))
                        ecri_applied = float(rng.uniform(0.02, 0.20))
                        # True causal move-out hazard: higher ECRI raises move-out sharply for short-tenure,
                        # high-supply, above-comp tenants, but barely moves sticky long-tenure climate tenants!
                        gap_to_comp = (in_pl * (1.0 + ecri_applied) - comp_m) / comp_m
                        elasticity_sens = (
                            1.95
                            - 0.032 * min(ten, 36)
                            - (0.35 if clim else 0.0)
                            + 0.09 * (sf_cap - 6.5)
                        )
                        logit = (
                            -1.55
                            + elasticity_sens * ecri_applied * 4.5
                            + 1.35 * max(0.0, gap_to_comp)
                            + 0.08 * (sf_cap - 6.5)
                            - 0.012 * (meta["metro_mobility"] - 100.0)
                            + float(rng.normal(0, 0.14))
                        )
                        moveout_12m = float(np.clip(1.0 / (1.0 + math.exp(-logit)), 0.04, 0.88))
                        coh = StorageTenantCohort(
                            period_end_date=q_dt,
                            available_date=q_dt + timedelta(days=12),
                            property_master_id=pid,
                            cohort_id=f"{pid}-C{c_i + 1}",
                            unit_size_band=band,
                            is_climate_controlled=clim,
                            tenure_months=ten,
                            tenant_count=cnt,
                            in_place_rate_monthly=round(in_pl, 2),
                            street_rate_monthly=round(street_m, 2),
                            competitor_street_rate_monthly=round(comp_m, 2),
                            trade_area_3mi_sf_per_capita=sf_cap,
                            housing_mobility_score=round(float(meta["metro_mobility"]), 1),
                            last_ecri_pct=round(ecri_applied, 4),
                            observed_12m_moveout_rate=round(moveout_12m, 4),
                        )
                        storage_cohort_rows.append(coh.model_dump())

        # Debt Tranche (80% of assets carry property-level financing)
        if idx_p % 5 != 0:
            ltv_init = {
                FundStrategy.CORE: 0.42,
                FundStrategy.CORE_PLUS: 0.56,
                FundStrategy.VALUE_ADD: 0.64,
                FundStrategy.OPPORTUNISTIC: 0.67,
                FundStrategy.ALT_SELF_STORAGE: 0.48,
                FundStrategy.ALT_HEALTHCARE_SENIOR: 0.55,
            }[FundStrategy(p["fund_strategy"])]
            is_flt = p["fund_strategy"] in {FundStrategy.VALUE_ADD, FundStrategy.OPPORTUNISTIC, FundStrategy.CORE_PLUS} and (idx_p % 3 != 0)
            mat_year = int(rng.choice([2027, 2027, 2028, 2028, 2029, 2030]))
            mat_month = int(rng.choice([3, 6, 9, 12]))
            mat_day = {3: 31, 6: 30, 9: 30, 12: 31}[mat_month]
            loan = DebtTranche(
                loan_id=f"LOAN-{idx_p + 1:04d}",
                property_master_id=pid,
                fund_id=p["fund_id"],
                lender_name=str(rng.choice(["MoneyCenter Bank", "LifeCo Debt", "CMBS Conduit", "Debt Fund IV", "Agency GSE"])),
                principal_balance=round(p["gav_usd"] * ltv_init, -5),
                is_floating=is_flt,
                coupon_or_spread_bps=round(float(rng.uniform(210, 315)), 0) if is_flt else round(float(rng.uniform(435, 585)), 0),
                sofr_cap_strike_bps=350.0 if is_flt else None,
                sofr_cap_expiry_date=date(2027, int(rng.choice([3, 6, 9, 12])), 28) if is_flt else None,
                maturity_date=date(mat_year, mat_month, mat_day),
                amortization_years=None if sec in {PropertySector.INDUSTRIAL, PropertySector.SELF_STORAGE, PropertySector.MULTIFAMILY} else 30,
                covenant_min_dscr=1.25,
                covenant_min_debt_yield=0.085,
                covenant_max_ltv=0.65,
            )
            debt_rows.append(loan.model_dump())

        # Commercial Leases for Office, Industrial, Retail, MOB (Pillar 1 Model 1.3)
        if sec in {PropertySector.OFFICE, PropertySector.INDUSTRIAL, PropertySector.RETAIL, PropertySector.MEDICAL_OFFICE}:
            n_leases = 3
            industries = ["Enterprise Tech", "Healthcare Systems", "3PL Logistics", "Financial Services", "Consumer Retail", "Legal & Advisory"]
            for l_i in range(n_leases):
                mkt_rent = float(rng.uniform(14.0, 68.0))
                in_pl_rent = mkt_rent * (float(rng.uniform(1.06, 1.32)) if sec == PropertySector.OFFICE else float(rng.uniform(0.84, 1.12)))
                exp_yr = int(rng.choice([2027, 2027, 2028, 2029, 2030]))
                edf = float(rng.choice([45, 85, 140, 260, 480, 720])) if sec == PropertySector.OFFICE else float(rng.choice([35, 65, 110, 195, 340]))
                lease = LeaseRecord(
                    lease_id=f"LSE-{idx_p + 1:03d}-{l_i + 1}",
                    property_master_id=pid,
                    tenant_parent_id=f"TEN-{(idx_p * 3 + l_i) % 45 + 1:03d}",
                    tenant_name=f"{industries[(idx_p + l_i) % len(industries)]} Corp #{(idx_p * 3 + l_i) % 45 + 1}",
                    tenant_industry=industries[(idx_p + l_i) % len(industries)],
                    sqft=round((p["net_rentable_sqft"] or 150_000) * float(rng.uniform(0.12, 0.34)), 0),
                    pct_of_property_revenue=round(float(rng.uniform(0.14, 0.36)), 3),
                    in_place_rent_psf=round(in_pl_rent, 2),
                    compstak_market_effective_rent_psf=round(mkt_rent, 2),
                    lease_expiry_date=date(exp_yr, int(rng.choice([3, 6, 9, 12])), 28),
                    tenant_edf_bps=edf,
                    building_obsolescence_score=round(float(np.clip((2026 - (p["year_built"] or 2005)) * 2.1 + rng.normal(0, 8), 8, 95)), 1),
                    is_subleased_or_dark=bool(sec == PropertySector.OFFICE and (idx_p + l_i) % 7 == 0),
                )
                lease_rows.append(lease.model_dump())

        # Historical IC Underwriting Archive (Pillar 4 Model 4.1)
        team = DEAL_TEAMS[idx_p % len(DEAL_TEAMS)]
        vintage = int(rng.choice([2019, 2020, 2021, 2022, 2023, 2024]))
        # Systematic deal-team & sector underwriting bias (optimism on exit cap & Yr 2 rent!)
        team_exit_bias_bps = {"East Coast Core": 25, "Sunbelt Value-Add": 68, "West Coast Logistics": 18, "Alternatives Specialty": 32}[team]
        sec_exit_shock_bps = 115 if sec == PropertySector.OFFICE else (45 if vintage in (2021, 2022) else 15)
        entry_cap = base_cap - (0.0055 if vintage in (2021, 2022) else 0.001)
        exit_uw = entry_cap + 0.0025
        exit_actual = exit_uw + (team_exit_bias_bps + sec_exit_shock_bps) / 10_000.0 + float(rng.normal(0, 0.0035))
        mkt_rent_surp = -0.028 if sec == PropertySector.OFFICE else (0.015 if sec in {PropertySector.INDUSTRIAL, PropertySector.SENIOR_LIVING_AL_MC} else -0.006)
        yr2_rent_uw = 0.036 + (0.014 if team == "Sunbelt Value-Add" else 0.004)
        team_rent_opt = 0.013 if team == "Sunbelt Value-Add" else (0.006 if team == "East Coast Core" else 0.002)
        yr2_rent_act = yr2_rent_uw - team_rent_opt + mkt_rent_surp + float(rng.normal(0, 0.009))
        yr2_opex_uw = 0.028
        yr2_opex_act = yr2_opex_uw + (0.042 if insurance_shock_asset else 0.014) + float(rng.normal(0, 0.008))
        target_irr = 0.085 if p["fund_strategy"] == FundStrategy.CORE else (0.145 if p["fund_strategy"] == FundStrategy.VALUE_ADD else 0.125)
        realized_irr = target_irr - 2.6 * (exit_actual - exit_uw) + 1.4 * (yr2_rent_act - yr2_rent_uw) - 0.8 * (yr2_opex_act - yr2_opex_uw)
        cap_b = p["gav_usd"] * (0.065 if p["fund_strategy"] == FundStrategy.VALUE_ADD else 0.022)
        cap_a = cap_b * float(rng.uniform(0.96, 1.24 if team == "Sunbelt Value-Add" else 1.12))

        uw = UnderwritingArchiveRecord(
            deal_id=f"IC-{vintage}-{idx_p + 1:04d}",
            property_master_id=pid,
            fund_id=p["fund_id"],
            sector=sec,
            vintage_year=vintage,
            deal_team=team,
            entry_cap_rate_uw=round(entry_cap, 4),
            exit_cap_rate_uw=round(exit_uw, 4),
            exit_cap_rate_actual_or_mark=round(float(np.clip(exit_actual, 0.035, 0.14)), 4),
            yr2_rent_growth_uw=round(yr2_rent_uw, 4),
            yr2_rent_growth_actual=round(yr2_rent_act, 4),
            yr2_opex_growth_uw=round(yr2_opex_uw, 4),
            yr2_opex_growth_actual=round(yr2_opex_act, 4),
            market_rent_surprise_pct=round(mkt_rent_surp, 4),
            target_irr_uw=round(target_irr, 4),
            realized_or_projected_irr=round(float(np.clip(realized_irr, -0.15, 0.30)), 4),
            capex_budget_usd=round(cap_b, 0),
            capex_actual_usd=round(cap_a, 0),
        )
        uw_rows.append(uw.model_dump())

    # 6. External Market CMBS Maturities (Moody's/Trepp surveillance proxy for Model 1.6 Distressed Sourcing)
    cmbs_rows: list[dict[str, Any]] = []
    for c_i in range(60):
        sm = submarket_defs[c_i % len(submarket_defs)]
        sec = sm["sector"]
        bal = round(float(rng.uniform(45e6, 290e6)), -5)
        # Mix of broken-capital-stack assets in strong submarkets (true rescue-capital alpha!)
        # and structurally broken office/overbuilt assets (value traps!)
        over_levered = (c_i % 3 != 0)
        dy_init = float(rng.uniform(0.056, 0.082)) if over_levered else float(rng.uniform(0.085, 0.112))
        noi_cmbs = round(bal * dy_init, 0)
        mat_yr = int(rng.choice([2027, 2027, 2028, 2028, 2029]))
        mat_mo = int(rng.choice([3, 6, 9, 12]))
        mat_day = {3: 31, 6: 30, 9: 30, 12: 31}[mat_mo]
        in_ss = bool(dy_init < 0.072 or (sec == PropertySector.OFFICE and c_i % 2 == 0))
        cmbs_rows.append(
            {
                "cmbs_loan_id": f"CMBS-2027-{c_i + 1:03d}",
                "property_name": f"External {sm['submarket_name']} {sec.value.replace('_', ' ').title()} #{c_i + 1:02d}",
                "sector": sec.value,
                "metro_name": sm["metro_name"],
                "cbsa_code": sm["cbsa_code"],
                "submarket_id": sm["submarket_id"],
                "loan_balance_usd": bal,
                "in_place_noi_usd": noi_cmbs,
                "coupon_pct": round(float(rng.uniform(0.036, 0.052)), 4),  # legacy low-rate 2017-2022 CMBS debt!
                "maturity_date": date(mat_yr, mat_mo, mat_day),
                "special_servicing_flag": in_ss,
                "delinquency_status": "60+ Days / Special Servicing" if in_ss else "Current (Maturity Watch)",
            }
        )

    tables: dict[str, pd.DataFrame] = {
        "properties": pd.DataFrame(properties),
        "financials": pd.DataFrame(fin_rows),
        "debt_tranches": pd.DataFrame(debt_rows),
        "argus_valuations": pd.DataFrame(argus_rows),
        "senior_living_metrics": pd.DataFrame(senior_rows),
        "self_storage_metrics": pd.DataFrame(storage_rows),
        "storage_ecri_cohorts": pd.DataFrame(storage_cohort_rows),
        "vendor_submarkets": pd.DataFrame(submarket_rows),
        "public_private_benchmarks": pd.DataFrame(benchmark_rows),
        "leases": pd.DataFrame(lease_rows),
        "underwriting_archive": pd.DataFrame(uw_rows),
        "external_cmbs_maturities": pd.DataFrame(cmbs_rows),
        "macro_quarters": macro_df,
    }

    counts: dict[str, int] = {}
    for name, df in tables.items():
        df.to_parquet(out / f"{name}.parquet", index=False)
        counts[name] = len(df)

    total_gav_b = tables["properties"]["gav_usd"].sum() / 1e9
    total_debt_b = tables["debt_tranches"]["principal_balance"].sum() / 1e9
    print(
        f"[SYNTHETIC] Generated $150B Institutional Lakehouse -> {out}\n"
        f"  Properties: {counts['properties']} | Total GAV: ${total_gav_b:.1f}B | Debt: ${total_debt_b:.1f}B\n"
        f"  Financials: {counts['financials']} | Submarkets: {counts['vendor_submarkets']} | "
        f"Senior Living: {counts['senior_living_metrics']} | Storage ECRI Cohorts: {counts['storage_ecri_cohorts']}"
    )
    return counts


if __name__ == "__main__":
    generate_all()
