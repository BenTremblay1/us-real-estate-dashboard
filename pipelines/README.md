# Data Ingestion & Feature Pipelines

- `public/` — **Phase 1 (Active Today):** FRED (`fred_macro.py`), BLS QCEW/wages, Census ACS/BPS, CMS Care Compare/PBJ/HCRIS (Senior Living), Zillow/Redfin, Public REIT filings (SEC EDGAR).
- `vendor/` — **Phase 2:** Standardized loaders for NCREIF, CoStar, CompStak, Moody's/Trepp, NIC MAP, Radius+/TractIQ.
- `internal/` — **Phase 3:** Warehouse/export connectors for Yardi/MRI Financials, Rent Rolls, Debt Schedules, ARGUS Enterprise, Underwriting/Budgets, Storage PMS, Senior Living EHR.
- `features/` — Point-in-time (`available_date <= forecast_origin`) panel feature builders.

All pipelines validate outputs against `src/pere_analytics/schemas/contracts.py`.
