# Institutional PERE Predictive Analytics Platform (v2.0)

An institutional-grade predictive modeling, risk-radar, and decision-intelligence platform engineered for a **~\$150B AUM Private Equity Real Estate (PERE) Asset Management firm** spanning **Diversified Commercial Real Estate Funds** (Multifamily, Industrial, Retail, Office) and **Alternative Specialty Funds** (**Self-Storage** and **Healthcare / Senior Living**).

> **Mission:** Avoid asymmetric land mines, surface alpha 2–4 quarters ahead of lagged appraisals, source off-market distressed CMBS rescue opportunities, pull causal operational levers, and turn institutional underwriting history into a compounding moat.

---

## Run the Entire Platform End-to-End

The repository ships with a mathematically coherent, **swappable \$150B synthetic lakehouse** (`pipelines/synthetic/generate_portfolio.py`) strictly validated against canonical Pydantic v2 contracts (`src/pere_analytics/schemas/contracts.py`). Every model executes with real institutional quant methods (**LightGBM + SHAP**, **`lifelines` Cox PH Survival**, **Split Conformalized Quantile Regression**, **`statsmodels` MixedLM**, **Dual Temporal Walk-Forward + Spatial Block CV**, and **Morgan–Rubin Stratified A/B Re-Randomization**):

```bash
# 1. Install full analytics stack + editable package
pip install -e ".[analytics,dev]"

# 2. Run public loaders + $150B lakehouse + all 14 flagship models + 22 BI tables
python3 pipelines/run_all.py

# 3. Compile queryable DuckDB analytical warehouse (6 verified Snowflake-parity GOLD views)
python3 pipelines/build_warehouse_db.py

# 4. Generate formatted Excel IT Onboarding Pack, Quarterly IC Decision Brief & v2 HTML Command Center
python3 pipelines/utils/generate_data_request_pack.py
python3 outputs/ic_memos/generate_ic_pack.py
python3 outputs/web_apps/build_command_center.py

# 5. Run Ruff lint + automated unit, adapter, QA & walk-forward integration test suite
ruff check src pipelines models tests outputs
pytest -v
```

---

## Swapping In Real Internal & Vendor Data (Zero Model Rewrites)

1. **Email IT / Fund Ops:** Send [`outputs/templates/PERE_Data_Onboarding_Request_Pack.xlsx`](outputs/templates/PERE_Data_Onboarding_Request_Pack.xlsx) and [`docs/05_it_data_request_spec.md`](docs/05_it_data_request_spec.md) for Wave 1–3 extracts.
2. **Resolve Entity Spine:** Run [`pere_analytics.entity_resolution.property_master`](src/pere_analytics/entity_resolution/property_master.py) to match Yardi, ARGUS, Debt, CoStar, and CMS IDs + fuzzy street addresses + geodesic proximity into canonical `property_master_id`.
3. **Run Swap-In Adapters with Automated DQ Gate:**
   - **Vendor:** `pipelines/vendor/ncreif_adapter.py`, `costar_compstak_adapter.py`, `moodys_cmbs_adapter.py`
   - **Internal:** `pipelines/internal/real_data_adapters.py` (Chatham Debt, Yardi Financials, ARGUS Valuations, IC Archive, Self-Storage PMS, Senior Living Ops)
   - **Prior NCREIF Notes/Extracts:** Drop into `context/prior_ncreif/` (raw CSVs in `data/01_raw/ncreif/`) and run `python3 context/prior_ncreif/reconcile_ncreif.py`.
4. **Re-run All 14 Models on Live Data:**
   ```bash
   python3 pipelines/run_all.py --staged-dir data/02_staged/production --skip-synthetic
   ```

---

## Repository Map

```text
.
├── .github/workflows/ci.yml             # Automated Ruff + Pytest + End-to-End CI
├── docs/
│   ├── 01_strategy_and_vision.md        # North Star, $150B impact math, 3-phase rollout
│   ├── 02_model_framing_catalog.md      # Classic ML -> PERE reframing + model blueprints
│   ├── 03_data_architecture.md          # Medallion layers, 3-tier sources, entity spine
│   ├── 04_visual_delivery_strategy.md   # Power BI / Tableau vs. Interactive HTML Apps
│   └── 05_it_data_request_spec.md       # Wave 1-3 IT/Snowflake/Yardi/ARGUS onboarding spec
│
├── context/prior_ncreif/                # Drop prior NCREIF context + run reconcile_ncreif.py
│
├── src/pere_analytics/                  # Shared, tested institutional Python package
│   ├── schemas/contracts.py             # Canonical Pydantic v2 point-in-time & Gold contracts
│   ├── entity_resolution/property_master.py # Fuzzy + geodesic Haversine + exact-ID crosswalk
│   ├── qa/data_quality.py               # Automated DQ Gate + look-ahead & quarantine checks
│   ├── quant/
│   │   ├── desmoothing.py               # Geltner (1993) appraisal desmoothing
│   │   ├── debt_stress.py               # Refinancing cliff DSCR/DY/LTV & equity cure math
│   │   └── validation.py                # Walk-forward embargo CV + Spatial Block MSA CV
│   └── connectors/warehouse.py          # Local lakehouse <-> Snowflake parity adapter
│
├── pipelines/
│   ├── run_all.py                       # Single-command 14-model end-to-end orchestrator
│   ├── build_warehouse_db.py            # Compiles queryable DuckDB warehouse + 6 GOLD views
│   ├── public/                          # FRED macro, CMS Senior Living, Census ACS 75+/85+
│   ├── vendor/                          # NCREIF, CoStar/CompStak, Moody's/Trepp CMBS adapters
│   ├── internal/real_data_adapters.py   # Yardi, Debt, ARGUS, IC, Storage PMS, Senior Living ETL
│   ├── synthetic/generate_portfolio.py  # Swappable $150B AUM institutional sandbox
│   └── utils/generate_data_request_pack.py # Builds formatted 9-tab Excel IT onboarding pack
│
├── models/                              # 14 executable flagship models + A/B designer
│   ├── 01_landmine_radar/
│   │   ├── debt_maturity_cliff.py              # 1.1 Monte Carlo CFaR Refi Cliff
│   │   ├── senior_living_operator_distress.py  # 1.2 LightGBM+Logit + SHAP + Cox PH Distress
│   │   ├── rollover_and_opex_radar.py          # 1.3 Cox PH Rollover & 1.4 Conformal OpEx CQR
│   │   ├── shadow_nav_appraisal_lag.py         # 1.5 Geltner Desmoothing + REIT Shadow NAV
│   │   └── cmbs_distressed_sourcing.py         # 1.6 External CMBS Distressed Rescue Buy Radar
│   ├── 02_alpha_discovery/
│   │   ├── supply_wave_inflection.py           # 2.1 Ridge+LightGBM + SHAP + Dual Temporal/Spatial CV
│   │   ├── hierarchical_beta_vs_alpha.py       # 2.2 statsmodels MixedLM (ICC) + Empirical Bayes
│   │   ├── sector_rotation_allocator.py        # 2.3 Desmoothed Cross-Sector Capital Allocator
│   │   └── ncreif_portfolio_attribution.py     # 2.4 NCREIF ODCE Brinson-Fachler Attribution
│   ├── 03_operational_levers/
│   │   ├── self_storage_ecri_engine.py         # 3.1 Causal ECRI Price-Elasticity Optimizer
│   │   ├── ecri_ab_experiment_designer.py      # 3.1B Morgan-Rubin Stratified A/B + CUPED Power
│   │   └── senior_living_margin_and_capex_roi.py # 3.2 Senior Margin & 3.3 Causal CapEx DiD
│   └── 04_underwriting_calibration/
│       └── ic_bias_and_argus_audit.py          # 4.1 IC Bias Audit & ARGUS Reality-Check CFaR
│
├── outputs/
│   ├── templates/PERE_Data_Onboarding_Request_Pack.xlsx  # Ready-to-send IT request workbook
│   ├── bi_exports/                      # 22 CSVs, SQL views, DAX pack, BI theme & playbook
│   ├── ic_memos/                        # Automated Quarterly_IC_Decision_Brief.md generator
│   └── web_apps/                        # Live v2 Command Center (US Map + SHAP) & Blueprint
└── tests/                               # Unit, adapter, QA, entity-resolution & E2E tests
```
