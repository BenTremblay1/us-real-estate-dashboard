# Institutional PERE Predictive Analytics Platform

A modular predictive modeling, risk-radar, and decision-intelligence repository designed for a **~\$150B AUM Private Equity Real Estate (PERE) Asset Management firm** spanning **Diversified Commercial Real Estate Funds** (Multifamily, Industrial, Retail, Office) and **Alternative Specialty Funds** (**Self-Storage** and **Healthcare / Senior Living**).

> **Mission:** Avoid asymmetric land mines, surface alpha 2–4 quarters ahead of lagged appraisals, pull causal operational levers, and turn institutional underwriting history into a compounding moat.

---

## Repository Structure

```text
.
├── docs/                                # Strategic blueprints & standards (start here)
│   ├── 01_strategy_and_vision.md        # North Star, $150B impact math, 3-phase rollout
│   ├── 02_model_framing_catalog.md      # Classic ML -> PERE reframing + 12 flagship models
│   ├── 03_data_architecture.md          # Medallion layers, 3-tier sources, entity spine
│   └── 04_visual_delivery_strategy.md   # Power BI / Tableau vs. Interactive HTML Apps
│
├── context/
│   └── prior_ncreif/                    # Drop prior NCREIF notes/schemas here (not raw data)
│
├── src/pere_analytics/                  # Shared, tested Python core package
│   ├── schemas/contracts.py             # Canonical Pydantic contracts (Public/Vendor/Internal/Gold)
│   ├── quant/
│   │   ├── desmoothing.py               # Geltner appraisal desmoothing (NCREIF & appraisals)
│   │   ├── debt_stress.py               # Refinancing cliff, DSCR/DY/LTV & equity cure math
│   │   └── validation.py                # Walk-forward expanding-window CV with embargo gaps
│   └── connectors/                      # Warehouse adapters (local DuckDB/Parquet <-> Snowflake)
│
├── pipelines/                           # Data ingestion & point-in-time feature pipelines
│   ├── public/                          # Phase 1: FRED, BLS/QCEW, Census, CMS, Zillow, REITs
│   ├── vendor/                          # Phase 2: NCREIF, CoStar, CompStak, Moody's/Trepp
│   ├── internal/                        # Phase 3: Yardi/MRI, Rent Roll, ARGUS, Underwriting, Debt
│   └── features/                        # Point-in-time cross-source feature engineering
│
├── models/                              # Organized by business decision, NOT by algorithm
│   ├── 01_landmine_radar/               # Debt cliffs, operator distress, rollover, OpEx, Shadow NAV
│   ├── 02_alpha_discovery/              # Supply-wave nowcaster, beta-vs-alpha, sector rotation
│   ├── 03_operational_levers/           # Self-Storage ECRI, Senior Living margin, CapEx ROI
│   └── 04_underwriting_calibration/     # IC bias audit, ARGUS reality check, probabilistic CFaR
│
├── data/                                # Medallion lakehouse (GITIGNORED for data security)
│   ├── 01_raw/                          # Immutable timestamped extracts
│   ├── 02_staged/                       # Cleaned, entity-resolved canonical tables
│   ├── 03_features/                     # Point-in-time ("as-of") panel features
│   └── 04_gold/                         # Model outputs serving Power BI, Tableau & HTML apps
│
├── outputs/                             # Decision delivery layer (all read from data/04_gold/)
│   ├── bi_exports/                      # Star-schema views/exports for Power BI & Tableau
│   ├── web_apps/                        # Interactive HTML executive briefs & IC simulators
│   └── ic_memos/                        # Version-locked Investment Committee exhibits
│
├── notebooks/                           # Numbered exploratory research & backtests
└── tests/                               # Automated schema, quant, and leakage-guard tests
```

---

## Quick Start

1. **Read the Playbook:** Start with [`docs/01_strategy_and_vision.md`](docs/01_strategy_and_vision.md) and [`docs/02_model_framing_catalog.md`](docs/02_model_framing_catalog.md).
2. **Explore the Interactive Strategy Blueprint:** Open [`outputs/web_apps/pere_analytics_blueprint.html`](outputs/web_apps/pere_analytics_blueprint.html) in any browser.
3. **Run Core Package Verification:**
   ```bash
   PYTHONPATH=src python3 -m unittest discover -s tests -v
   ```
4. **Install Full Analytics Stack (when ready for modeling):**
   ```bash
   python3 -m venv .venv && source .venv/bin/activate
   pip install -e ".[analytics,dev]"
   ```
5. **Run Phase 1 Public Macro Ingestion (FRED):**
   ```bash
   export FRED_API_KEY="your_key_here"
   PYTHONPATH=src python3 pipelines/public/fred_macro.py
   ```
