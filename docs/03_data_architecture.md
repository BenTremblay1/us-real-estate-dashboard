# Data Architecture & Multi-Source Blending Blueprint

> **Design Principle:** Build one canonical, point-in-time data architecture that works seamlessly **locally today (DuckDB + Parquet + Public APIs)** and scales 1-to-1 into an institutional warehouse (**Snowflake / Databricks**) as vendor and internal feeds come online.

---

## 1. Medallion Lakehouse Architecture

| Layer | Local Folder | Warehouse Equivalent | Purpose & Rules |
| :--- | :--- | :--- | :--- |
| **01 Raw (Bronze)** | `data/01_raw/` | `RAW.*` | Immutable snapshots of source extracts (FRED JSON, CMS CSVs, CoStar exports, Yardi dumps, ARGUS XML/CSV). Always stamped with `ingested_at` and `as_of_date`. Never edited in place. |
| **02 Staged (Silver)** | `data/02_staged/` | `STAGED.*` | Cleaned, typed, entity-resolved tables adhering strictly to `src/pere_analytics/schemas/contracts.py`. Standardized IDs (`property_master_id`, `cbsa_code`, `submarket_id`, `operator_id`). |
| **03 Features** | `data/03_features/` | `FEATURES.*` | **Point-in-time ("as-of")** engineered panel features: lagged macro indicators, desmoothed NCREIF series, 3-mile trade-area supply ratios, rolling EBITDAR coverage, WALT cliffs. Zero look-ahead leakage allowed. |
| **04 Gold (Serving)** | `data/04_gold/` | `GOLD.*` | **Single Source of Truth** for all model predictions, risk flags, attribution tables, and stress scenarios. Consumed directly by **Power BI, Tableau, HTML Web Apps, and IC Memos**. |

---

## 2. Three-Tier Data Inventory

### Tier 1 — Free Public Data (Live & Actionable Today)

| Source | Key Datasets / Series | Grain & Cadence | Primary PERE Signal Value |
| :--- | :--- | :--- | :--- |
| **Federal Reserve (FRED)** | 2Y/10Y Treasury, SOFR, HY OAS, BAA Spread, **SLOOS (CRE Lending Standards `DRTSCILM`/`SUBLPDRCSC`)**, Construction PPI, Housing Starts, CPI | National / MSA · Daily–Quarterly | Macro regimes, refinancing spreads, credit availability cliffs (leads CRE cap rates by 2–4Q) |
| **BLS (QCEW / CES / LAUS)** | Employment & wages by NAICS (Warehousing `493`, Healthcare/Nursing `622/623`, Office-using Prof/Fin/Tech) | County / MSA · Monthly–Quarterly | Local tenant demand velocity; **RN & aide wage inflation** for Senior Living margin stress |
| **U.S. Census (ACS / BPS / LODES)** | **75+ and 85+ senior population growth**, household formation, migration flows, Building Permits Survey (multifamily/SF) | Tract / ZIP / County · Monthly–Annual | Supply pipeline early warning (permits precede deliveries by 18–24M); Senior Living demand wave |
| **CMS (Care Compare, PBJ, HCRIS)** | **Payroll-Based Journal (daily nurse/agency hours)**, facility star ratings, deficiency citations, SNF cost reports & occupancy | Facility-level · Quarterly | **Free institutional goldmine** for Healthcare/Senior Living operator distress & local competitive benchmarks |
| **Zillow (ZORI/ZHVI) & Redfin** | Home prices, asking rents, active listings, housing turnover / days-on-market | ZIP / MSA · Monthly | Rent-vs-buy spread (Multifamily retention) & **housing mobility** (top demand driver for Self-Storage!) |
| **SEC EDGAR (Public REITs)** | Quarterly SSNOI, occupancy, leasing spreads, street rates & implied cap rates (PSA, EXR, CUBE; WELL, VTR, OHI; PLD, EQR, AVB, BXP, SPG) | Sector / Market · Quarterly (Real-time equity price daily) | **2–4 quarter leading indicator** of private NCREIF valuation inflections & operating fundamentals |
| **FEMA / NOAA** | National Risk Index (flood, hurricane, wildfire, hail exposure) | Census Tract · Static/Annual | Insurance blowout risk screening & climate resilience underwriting |

### Tier 2 — Purchased Institutional Vendor Data (Phase 2)

| Vendor | Key Datasets | Join Keys | Unique Signal Unlocked |
| :--- | :--- | :--- | :--- |
| **NCREIF** | NPI, ODCE, Expanded NPI (income return, appreciation return, cap rates, NOI growth by sector/MSA) | `sector`, `cbsa_code`, `quarter` | Institutional peer benchmark; inputs for **Geltner appraisal desmoothing** & beta-vs-alpha attribution |
| **CoStar** | Property inventory, under-construction/proposed deliveries, asking rents, vacancy, absorption, comp sales | `costar_property_id`, `submarket_id`, lat/lon | Granular supply-wave timing, submarket fundamentals, replacement cost & cap-rate comps |
| **CompStak** | Executed commercial leases (starting rent, **net effective rent**, free rent, TI, escalations, lease term) | `submarket_id`, address/lat-lon, `quarter` | **Far sharper than CoStar asking rents** — captures hidden concession spikes 2–3Q before face rents drop |
| **Moody's Analytics CRE / Trepp** | CMBS loan performance, special servicing, maturity dates, DSCR, submarket forecasts, tenant EDF credit | `loan_id`, `cbsa_code`, `tenant_entity_id` | External distressed debt pipeline, credit spread stress, tenant default hazard |
| **Alt-Sector Specialists (Optional)** | **NIC MAP Vision** (Senior Living supply/census/rates), **Radius+ / TractIQ** (Self-Storage 3-mile SF/capita & street rates), **Placer.ai** (foot traffic) | Trade-area polygon / H3 hex / facility ID | Hyper-local competitive intelligence for Self-Storage & Senior Living funds |

### Tier 3 — Internal Proprietary Firm Data (Phase 3 — The Moat)

| Internal Domain | Typical Source Systems | Key Entities & Fields | Analytical Moat Created |
| :--- | :--- | :--- | :--- |
| **Property Financials & Budgets** | Yardi, MRI, RealPage, Oracle/SAP | Monthly/quarterly actuals vs. budget P&L (GPR, concessions, bad debt, OpEx by line item, NOI, CapEx) | OpEx drift detection, NOI nowcasting, real-time asset attribution |
| **Occupancy, Rent Rolls & Tenants** | Yardi, MRI, SiteLink / Storable (Storage), PointClickCare / Yardi Senior | Unit/lease-level start/end dates, in-place rent, ECRI history, move-in/out dates, tenant industry, acuity care tier | Lease rollover survival, Self-Storage ECRI elasticity, Senior Living RevPOR & LOS |
| **Underwriting & IC Memos** | Deal models (Excel), DealCloud, IC archives | Original acquisition assumptions (entry/exit cap, Year 1–5 NOI/rent/OpEx growth, CapEx budget, target IRR) | **Systematic IC bias audit** across deal teams, sectors, and vintages |
| **Valuation & Appraisals** | **ARGUS Enterprise**, Altus, Third-party appraisal logs | DCF cash flow assumptions, market rent growth, renewal %, downtime, discount rate, exit cap, appraised value | **ARGUS reality check**, appraisal lag/stale mark detection |
| **Debt & Capital Stack** | Chatham Financial, Debt schedules, Treasury | Loan balance, fixed/floating, index + spread, rate cap strike & expiry, maturity date, DSCR/DY/LTV covenants | **Portfolio-wide Refinancing Cliff & Cash-Flow-at-Risk Radar** |

---

## 3. Entity Resolution Spine (The Hardest — and Most Important — Engineering Step)

Predictive blending fails when `123 Main St.` in Yardi doesn't join cleanly to CoStar, ARGUS, CMS, and Census tracts. Every staged table must map onto **five canonical keys**:

1. **`property_master_id`** — Firm-wide immutable UUID bridging Yardi, ARGUS, Debt Schedule, CoStar ID, and CMS Certification Number (CCN).
2. **Spatial Spine (`lat`, `lon`, `h3_res7`, `h3_res9`, `census_tract_fips`, `cbsa_code`)** — Enables exact 1-/3-/5-mile trade-area joins (essential for Self-Storage and Senior Living) and effortless joins to Census, BLS, FEMA, and Zillow.
3. **`submarket_id` + `sector_taxonomy`** — Normalized property taxonomy (`multifamily`, `industrial`, `office`, `retail`, `self_storage`, `senior_living_il`, `senior_living_al_mc`, `skilled_nursing`, `medical_office`).
4. **`operator_id` / `jv_partner_id`** — Standardized manager/operator entity across funds so Hierarchical Alpha models detect operator-wide drift across multiple properties.
5. **`tenant_parent_id`** — Rolls up subsidiary DBAs to parent corporate credit entities for portfolio concentration & rollover risk.

---

## 4. Point-in-Time ("As-Of") Discipline

Macro and real estate data suffer heavily from **reporting lags and revisions**:
* Q4 NCREIF data is released ~4–6 weeks into Q1.
* BLS QCEW lags ~5 months and gets revised.
* Internal quarterly closes finalize 15–30 days post-quarter-end.

**Rule:** Every feature table stores both `period_end_date` (what quarter the data describes) and `available_date` (when a decision-maker actually knew it). Model training joins strictly on `available_date <= forecast_origin_date`.
