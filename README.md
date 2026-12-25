# Institutional PERE Predictive Analytics Platform

A modular predictive modeling, risk-radar, and decision-intelligence platform engineered for a **~\$150B AUM Private Equity Real Estate (PERE) Asset Management firm** spanning **Diversified Commercial Real Estate Funds** (Multifamily, Industrial, Retail, Office) and **Alternative Specialty Funds** (**Self-Storage** and **Healthcare / Senior Living**).

> **Mission:** Avoid asymmetric land mines, surface alpha 2–4 quarters ahead of lagged appraisals, pull causal operational levers, and turn institutional underwriting history into a compounding moat.

---

## Run the Entire Platform End-to-End (1 Command)

The repository ships with a mathematically coherent, **swappable \$150B synthetic lakehouse** (`pipelines/synthetic/generate_portfolio.py`) adhering strictly to canonical Pydantic contracts (`src/pere_analytics/schemas/contracts.py`). Every model trains, runs expanding-window walk-forward validation, emits standardized Gold signals, exports Power BI / Tableau star-schema tables, and hydrates the interactive HTML Command Center:

```bash
# 1. Install analytics stack + editable package
pip install -e ".[analytics,dev]"

# 2. Run public loaders + synthetic $150B lakehouse + all 12 flagship models + BI exports
python3 pipelines/run_all.py

# 3. Rebuild the live-hydrated interactive HTML Command Center
python3 outputs/web_apps/build_command_center.py

# 4. Run automated unit + end-to-end walk-forward verification suite
pytest -v
```

### Swapping In Live Internal & Vendor Data (Zero Model Rewrites)

When Snowflake / Yardi / ARGUS / NCREIF / CoStar / CompStak / Moody's tables come online, point `pipelines/vendor/` and `pipelines/internal/` to write those exact canonical Parquet contracts into `data/02_staged/production/` and run:

```bash
python3 pipelines/run_all.py --staged-dir data/02_staged/production --skip-synthetic
```

---

## Repository Structure

```text
.
├── docs/                                # Strategic blueprints & standards
│   ├── 01_strategy_and_vision.md        # North Star, $150B impact math, 3-phase rollout
│   ├── 02_model_framing_catalog.md      # Classic ML -> PERE reframing + 12 flagship models
│   ├── 03_data_architecture.md          # Medallion layers, 3-tier sources, entity spine
│   └── 04_visual_delivery_strategy.md   # Power BI / Tableau vs. Interactive HTML Apps
│
├── context/prior_ncreif/                # Drop prior NCREIF notes/schemas here (not raw data)
│
├── src/pere_analytics/                  # Shared, tested core Python package
│   ├── schemas/contracts.py             # Canonical Pydantic contracts (Public/Vendor/Internal/Gold)
│   ├── quant/
│   │   ├── desmoothing.py               # Geltner (1993) appraisal desmoothing
│   │   ├── debt_stress.py               # Refinancing cliff, DSCR/DY/LTV & equity cure math
│   │   └── validation.py                # Walk-forward expanding-window CV with embargo gaps
│   └── connectors/warehouse.py          # Local medallion store <-> Snowflake config parity
│
├── pipelines/                           # Data ingestion, swappable sandbox & orchestrator
│   ├── run_all.py                       # Single-command end-to-end orchestrator
│   ├── public/                          # Phase 1: FRED macro, CMS Senior Living, Census ACS 75+/85+
│   ├── synthetic/generate_portfolio.py  # Swappable $150B institutional sandbox generator
│   ├── vendor/                          # Phase 2 adapters (NCREIF, CoStar, CompStak, Moody's)
│   ├── internal/                        # Phase 3 adapters (Yardi/MRI, Rent Roll, ARGUS, Debt)
│   └── features/                        # Point-in-time feature builders
│
├── models/                              # 12 executable flagship models organized by decision
│   ├── 01_landmine_radar/
│   │   ├── debt_maturity_cliff.py              # 1.1 Joint-Path Monte Carlo Refi Cliff CFaR
│   │   ├── senior_living_operator_distress.py  # 1.2 2Q-Ahead CMS/Agency Distress Hazard
│   │   ├── rollover_and_opex_radar.py          # 1.3 Competing-Risk Rollover & 1.4 Quantile OpEx
│   │   └── shadow_nav_appraisal_lag.py         # 1.5 Geltner Desmoothing + REIT Shadow-NAV Nowcast
│   ├── 02_alpha_discovery/
│   │   ├── supply_wave_inflection.py           # 2.1 Walk-Forward 4Q Supply-Wave Rent Nowcaster
│   │   ├── hierarchical_beta_vs_alpha.py       # 2.2 Empirical-Bayes Market Beta vs. Operator Alpha
│   │   └── sector_rotation_allocator.py        # 2.3 Desmoothed Cross-Sector Capital Allocator
│   ├── 03_operational_levers/
│   │   ├── self_storage_ecri_engine.py         # 3.1 Causal ECRI Move-Out Elasticity Optimizer
│   │   └── senior_living_margin_and_capex_roi.py # 3.2 Senior Acuity/Labor & 3.3 CapEx Diff-in-Diff
│   └── 04_underwriting_calibration/
│       └── ic_bias_and_argus_audit.py          # 4.1 IC Underwriting Bias & ARGUS CFaR Calibration
│
├── data/                                # Medallion lakehouse (GITIGNORED for data security)
├── outputs/
│   ├── bi_exports/                      # Star-schema CSVs + powerbi_tableau_setup.sql views
│   ├── web_apps/
│   │   ├── build_command_center.py      # Hydrates live Command Center from Gold JSON bundle
│   │   ├── pere_command_center.html     # Live data-driven Executive Command Center
│   │   └── pere_analytics_blueprint.html# Interactive Strategy Blueprint & Reframing Explorer
│   └── ic_memos/                        # Version-locked Investment Committee exhibits
└── tests/                               # Automated unit + end-to-end walk-forward test suite
```
