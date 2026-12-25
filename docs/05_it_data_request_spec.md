# Enterprise IT & Data Onboarding Request Specification

> **Audience:** Firm Data Engineering, Snowflake/DW Administrators, Fund Accounting (Yardi/MRI), Valuations (ARGUS Enterprise), Capital Markets (Chatham/Debt), Self-Storage Ops (SiteLink/Storable), Senior Living JV Ops, and Vendor Data Administrators.  
> **Companion File:** [`outputs/templates/PERE_Data_Onboarding_Request_Pack.xlsx`](../outputs/templates/PERE_Data_Onboarding_Request_Pack.xlsx) — Ready-to-distribute Excel workbook containing exact column definitions, data types, validation rules, and anonymized example rows for every feed below.

---

## 1. Guiding Rollout Order (Minimum Viable Extracts First)

Do **not** block Phase 1 value waiting for a full enterprise data warehouse integration. Pull extracts in **three fast waves**—each wave unlocks immediate boardroom deliverables:

| Wave | Target Timeline | Required Extracts (Minimal) | Flagship Models Unlocked Immediately |
| :--- | :--- | :--- | :--- |
| **Wave 1A (Capital Markets Quick Win)** | Week 1 | `01_PropertyMaster_Crosswalk` + `02_Debt_Schedule` + Trailing-12M NOI | **1.1 Monte Carlo Debt Maturity Wall & Refi Cliff Radar** |
| **Wave 1B (Alt Funds Quick Win)** | Weeks 2–3 | `06_SelfStorage_PMS_ECRI` **OR** Senior Living Facility Address/CCN list (joined to free live CMS + Census) | **3.1 Self-Storage ECRI Elasticity + A/B Pilot** / **1.2 Senior Living Distress Atlas** |
| **Wave 2 (Institutional Benchmarks)** | Weeks 3–6 | `08_Vendor_NCREIF_CoStar` (NCREIF NPI/ODCE, CoStar submarkets, CompStak executed leases, Moody's/Trepp CMBS) | **1.5 Shadow-NAV**, **1.6 CMBS Distressed Sourcing**, **2.1 Supply-Wave Nowcaster**, **2.4 NCREIF Brinson Attribution** |
| **Wave 3 (Full Proprietary Moat)** | Months 2–3 | `03_Yardi_Financials`, `04_ARGUS_Valuations`, `05_IC_Underwriting_Archive`, `07_SeniorLiving_EHR_CMS`, Commercial Rent Rolls | **1.3 Rollover Survival**, **1.4 OpEx Quantile Drift**, **2.2 Hierarchical Operator Alpha**, **3.3 Causal CapEx DiD**, **4.1 IC Bias Audit** |

---

## 2. Non-Negotiable Data Hygiene Rules

1. **Point-in-Time Discipline (`period_end_date` + `available_date`):** Every historical time-series extract MUST include both what quarter the number represents (`period_end_date`) AND when it was finalized/posted (`available_date`, e.g., quarter-end + 25 days for Yardi close, +35 days for ARGUS/NCREIF). Never overwrite historical revisions without snapshotting `available_date`.
2. **One `PropertyMaster` Crosswalk (`01_PropertyMaster_Crosswalk`):** Resolve `Yardi Property Code ↔ ARGUS Model ID ↔ Chatham Loan ID ↔ CoStar Property ID ↔ CMS CCN ↔ Lat/Lon` once. Our fuzzy + geospatial matcher (`pere_analytics.entity_resolution.property_master`) automates matching where external IDs are missing.
3. **Zero PII / Tenant SSNs:** Exclude individual residential/senior-living resident names, SSNs, PHI/HIPAA medical records, and storage customer names/emails. Use hashed/anonymized `cohort_id` or facility-level aggregations (`StorageTenantCohort`, `SeniorLivingFacilityMetrics`). Commercial corporate tenant parent names (`tenant_parent_id`) are permitted for credit concentration analysis.
4. **Delivery Format:** Parquet or UTF-8 CSV dropped into `data/01_raw/<source>/` (or exposed as read-only Snowflake views in `PERE_ANALYTICS_DB.STAGED`). Never email raw firm financials outside encrypted corporate storage or commit data files to Git.

---

## 3. Canonical Extract Specifications (Summary)

### 3.1 `01_PropertyMaster_Crosswalk` (1 Row per Active + Disposed Property)
* **Primary Key:** `property_master_id` (immutable firm UUID)
* **Required Columns:** `property_master_id`, `property_name`, `fund_id`, `fund_strategy`, `sector`, `street_address`, `city`, `state`, `zip_code`, `cbsa_code`, `latitude`, `longitude`, `gav_usd`, `year_built`, `asset_class`
* **External Crosswalk Keys (Optional where N/A):** `yardi_property_code`, `argus_property_id`, `costar_property_id`, `cms_ccn`, `operator_id`, `operator_name`, `submarket_id`, `net_rentable_sqft`, `units_or_beds`

### 3.2 `02_Debt_Schedule` (1 Row per Loan Tranche — Chatham / Treasury)
* **Required Columns:** `loan_id`, `property_master_id`, `fund_id`, `lender_name`, `principal_balance`, `is_floating` (`TRUE`/`FALSE`), `coupon_or_spread_bps` (fixed coupon bps OR floating spread over SOFR bps), `maturity_date` (`YYYY-MM-DD`)
* **Strongly Recommended:** `sofr_cap_strike_bps`, `sofr_cap_expiry_date`, `amortization_years` (blank if IO), `covenant_min_dscr`, `covenant_min_debt_yield`, `covenant_max_ltv`

### 3.3 `03_Yardi_Financials` (Quarterly Property P&L — Min 12–20 Quarters History)
* **Required Columns:** `property_master_id`, `period_end_date`, `available_date`, `gross_potential_revenue`, `concessions_and_vacancy`, `effective_gross_income`, `opex_insurance`, `opex_property_tax`, `opex_payroll_and_agency`, `opex_other`, `noi_actual`, `noi_budget`, `capex_spent`, `occupancy_rate`
* **Value-Add Attribution Field:** `renovated_flag` (`TRUE`/`FALSE`) or renovation completion date for Causal CapEx Diff-in-Diff (Model 3.3).

### 3.4 `04_ARGUS_Valuations` (Quarterly Appraisal / ARGUS Enterprise DCF Exports)
* **Required Columns:** `property_master_id`, `period_end_date`, `available_date`, `appraised_value`, `going_in_cap_rate`, `exit_cap_rate`, `discount_rate`, `assumed_market_rent_growth_yr1`, `assumed_opex_growth_yr1`, `assumed_renewal_prob`, `assumed_downtime_months`

### 3.5 `05_IC_Underwriting_Archive` (1 Row per Historical Acquisition — Vintages 2017–Present)
* **Required Columns:** `deal_id`, `property_master_id`, `fund_id`, `sector`, `vintage_year`, `deal_team`, `entry_cap_rate_uw`, `exit_cap_rate_uw`, `exit_cap_rate_actual_or_mark`, `yr2_rent_growth_uw`, `yr2_rent_growth_actual`, `yr2_opex_growth_uw`, `yr2_opex_growth_actual`, `target_irr_uw`, `realized_or_projected_irr`, `capex_budget_usd`, `capex_actual_usd`

### 3.6 `06_SelfStorage_PMS_ECRI` (Quarterly Unit-Cohort Aggregations — Zero PII)
* **Required Columns:** `property_master_id`, `period_end_date`, `available_date`, `unit_size_band` (`small_5x5` / `medium_10x10` / `large_10x20`), `is_climate_controlled`, `tenure_months`, `tenant_count`, `in_place_rate_monthly`, `street_rate_monthly`, `competitor_street_rate_monthly`, `trade_area_3mi_sf_per_capita`, `last_ecri_pct`, `observed_12m_moveout_rate`

### 3.7 `07_SeniorLiving_EHR_CMS` (Quarterly Facility Operational Telemetry — Zero PHI)
* **Required Columns:** `property_master_id`, `operator_id`, `operator_name`, `period_end_date`, `available_date`, `census_occupancy`, `revpor_monthly`, `care_fee_capture_pct`, `ebitdar_margin`, `ebitdar_coverage_ratio`, `agency_labor_pct_of_payroll`, `rn_turnover_annualized`, `cms_overall_star_rating`, `cms_deficiency_count_12m`

### 3.8 `08_Vendor_Feeds` (NCREIF, CoStar, CompStak, Moody's/Trepp)
* Supported out-of-the-box via flexible column-aliasing adapters in `pipelines/vendor/`:
  * `pipelines/vendor/ncreif_adapter.py` (NPI / ODCE / Expanded NPI quarterly CSV/Excel)
  * `pipelines/vendor/costar_compstak_adapter.py` (CoStar submarket pipeline + CompStak executed lease comps)
  * `pipelines/vendor/moodys_cmbs_adapter.py` (External CMBS maturities, DSCR, special servicing for distressed sourcing)

---

## 4. Snowflake Read-Only View Template (For Enterprise DW Teams)

```sql
-- Example read-only contract view in Snowflake exposing Yardi actuals cleanly
CREATE OR REPLACE SECURE VIEW PERE_ANALYTICS_DB.STAGED.VW_FINANCIAL_PERIOD AS
SELECT
    pm.property_master_id,
    gl.quarter_end_dt                                           AS period_end_date,
    DATEADD(day, 25, gl.quarter_end_dt)                         AS available_date,
    SUM(CASE WHEN gl.acct_group = 'GPR' THEN gl.amt END)        AS gross_potential_revenue,
    ABS(SUM(CASE WHEN gl.acct_group IN ('VAC','CONC') THEN gl.amt END)) AS concessions_and_vacancy,
    SUM(CASE WHEN gl.acct_group = 'EGI' THEN gl.amt END)        AS effective_gross_income,
    SUM(CASE WHEN gl.acct_sub = 'INSURANCE' THEN gl.amt END)    AS opex_insurance,
    SUM(CASE WHEN gl.acct_sub = 'RE_TAX' THEN gl.amt END)       AS opex_property_tax,
    SUM(CASE WHEN gl.acct_sub IN ('PAYROLL','AGENCY') THEN gl.amt END) AS opex_payroll_and_agency,
    SUM(CASE WHEN gl.acct_group = 'OPEX_OTHER' THEN gl.amt END) AS opex_other,
    SUM(CASE WHEN gl.acct_group = 'NOI' THEN gl.amt END)        AS noi_actual,
    SUM(CASE WHEN gl.acct_group = 'NOI_BUDGET' THEN gl.amt END) AS noi_budget,
    SUM(CASE WHEN gl.acct_group = 'CAPEX' THEN gl.amt END)      AS capex_spent,
    AVG(occ.physical_occ_pct)                                   AS occupancy_rate
FROM ERP_PROD.YARDI.FACT_GL_QUARTERLY gl
JOIN PERE_ANALYTICS_DB.STAGED.DIM_PROPERTY_MASTER pm
  ON gl.yardi_prop_code = pm.yardi_property_code
LEFT JOIN ERP_PROD.YARDI.FACT_OCCUPANCY occ
  ON gl.yardi_prop_code = occ.yardi_prop_code
 AND gl.quarter_end_dt = occ.quarter_end_dt
GROUP BY 1, 2, 3;
```
