# Institutional PERE Predictive Analytics — Strategy & North Star

> **Scope:** ~\$150B AUM Private Equity Real Estate (PERE) Asset Management Platform  
> **Mandates:** Diversified Commercial Real Estate Funds (Core / Core-Plus / Value-Add across Multifamily, Industrial, Retail, Office) + Dedicated Alternative Funds (**Self-Storage** and **Healthcare / Senior Living**).

---

## 1. The Mandate: Avoid Land Mines, Find Alpha, Eliminate Clutter

At \$150B in AUM, analytics cannot be an academic side project or a wall of passive BI charts. Every model, dataset, and visual in this repository must answer a single test:

> **What specific capital allocation, asset management, pricing, financing, or disposition decision changes because of this output—and how many basis points is it worth?**

At this scale, small basis-point edges compound into institutional dominance:

| Value Lever | Modest Annual Impact | Dollar Value on \$150B AUM |
| :--- | :---: | :---: |
| **Landmine Avoidance** (early refinancing intervention, distressed operator swap, CapEx/OpEx blowout halt) | +25–50 bps drawdown avoided | **\$375M – \$750M** |
| **Market Timing & Relative-Value Alpha** (entering/exiting submarkets 2–4 quarters ahead of NCREIF appraisals) | +50–100 bps excess return | **\$750M – \$1.5B** |
| **Operational Pricing & Margin Uplift** (Self-Storage ECRI optimization, Senior Living labor/acuity margin, CapEx ROI) | +100–250 bps NOI lift on alt/value-add sleeves | **\$200M – \$500M+ value created** (at 5–6% cap) |
| **Underwriting & Valuation Calibration** (eliminating systematic IC bias & stale ARGUS marks) | Reduced dispersion & tighter capital allocation | **Structural firm moat** |

---

## 2. The Four Strategic Pillars

Rather than organizing analytics by algorithm (regression, trees, clustering) or by raw vendor feed, we organize the entire platform around **four business-outcome pillars**:

```mermaid
flowchart LR
    D["Layered Data Spine\nPublic -> Vendor -> Internal"] --> P1["1. Landmine Radar\n(Protect Downside)"]
    D --> P2["2. Alpha Discovery\n(Find Mispricing & Timing)"]
    D --> P3["3. Operational Levers\n(Causal NOI Uplift)"]
    D --> P4["4. Underwriting Calibration\n(Close Feedback Loop)"]
    P1 --> G["Gold Prediction & Signal Layer\n(Snowflake / Parquet)"]
    P2 --> G
    P3 --> G
    P4 --> G
    G --> BI["Power BI / Tableau\nRecurring Watchlists & Scorecards"]
    G --> WEB["Interactive HTML Apps\nIC Scenario Simulators & Maps"]
```

### Pillar 1 — Landmine Radar (Protect Downside First)
Real estate returns are **negatively skewed**: a few overlooked debt cliffs, failing senior-living operators, structural lease rollovers, or insurance/tax blowouts erase years of careful asset selection. Landmine models run continuously to flag asymmetric risks **2–6 quarters before they hit GAAP NOI or third-party appraisals**.

### Pillar 2 — Alpha Discovery (Beat the Benchmark Ahead of the Lag)
Private commercial real estate is structurally inefficient because institutional benchmarks (NCREIF NPI / ODCE) are appraisal-based and lag true clearing markets by **2–4 quarters**. By fusing high-frequency public signals, executed lease comps, supply pipelines, and hierarchical asset benchmarking, we separate **market beta** from **asset/operator alpha** and position ahead of consensus.

### Pillar 3 — Operational Levers (High-Velocity Alt & Value-Add Uplift)
Our alternative funds—**Self-Storage** and **Healthcare / Senior Living**—are operating businesses wrapped in real estate. Unlike 10-year NNN leases, operational decisions (ECRI rate pushes, unit-level promotions, care-level acuity capture, agency nurse substitution, renovation scope) pay off directly in quarterly NOI and lend themselves to **causal uplift and elasticity modeling**.

### Pillar 4 — Underwriting Calibration (Institutional Memory as a Moat)
Most \$100B+ firms leave their greatest proprietary dataset untouched: **a decade of Investment Committee (IC) memos, original underwriting models, annual budgets, and ARGUS DCFs compared against actual realized performance**. Auditing systematic forecast bias (e.g., chronic optimism on exit cap rates, lease-up velocity, or OpEx inflation) turns institutional history into an uncopyable competitive edge.

---

## 3. Phased Rollout: Deliver Value Today While Scaling to Full Data Moat

Do **not** wait for every internal Yardi/ARGUS/Snowflake feed and vendor contract to land before generating insights. Build in three compounding waves where every phase uses the exact same canonical schemas (`src/pere_analytics/schemas/contracts.py`):

### Phase 1 — Public Signal Foundation (Weeks 1–6 | Zero Data Blockers)
* **Data Active Today:** FRED (rates, credit spreads, SLOOS CRE lending standards, CPI/PPI), BLS (QCEW county/sector wages & jobs, nurse wages), Census (ACS 75+/85+ senior demographics, Building Permits Survey, migration), Zillow/Redfin (rent-vs-buy spread, housing mobility), **CMS Care Compare / PBJ / HCRIS** (free goldmine for Senior Living staffing, occupancy, quality), Public REIT filings via SEC EDGAR (leading indicators for PSA/EXR/CUBE, WELL/VTR/OHI, PLD/EQR/BXP).
* **Immediate Deliverables:**
  * Macro Regime & CRE Credit Stress Monitor (SLOOS + CMBS/HY spreads + Treasury curve).
  * Public-to-Private Lead-Lag Signal Tracker (REIT implied cap rates & SSNOI leading NCREIF).
  * Free Senior Living Market & Operator Risk Atlas (CMS PBJ staffing spikes + 75+/85+ demographic growth by MSA/county).
  * Self-Storage Demand/Mobility Indicator (housing turnover + household formation by metro).

### Phase 2 — Institutional Vendor Blending (Months 2–4)
* **Data Added:** NCREIF (NPI/ODCE benchmarks), CoStar (submarket inventory, under-construction pipeline, asking rents, sales comps), CompStak (actual executed rents, concessions, TI/LC), Moody's Analytics CRE / Trepp (CMBS distress, maturity walls, EDF tenant credit), plus specialty feeds if available (NIC MAP for Senior Living, Radius+/TractIQ for Self-Storage).
* **Major Upgrades Unlocked:**
  * True **Geltner Appraisal Desmoothing** & Shadow-NAV Nowcasting vs. NCREIF.
  * **Submarket Supply-Wave & Effective Rent Inflection Model** (CoStar pipeline + CompStak net effective rents + BLS jobs).
  * **External CMBS Maturity Wall & Distressed Acquisition Pipeline** (finding forced sellers before assets hit the open market!).

### Phase 3 — Proprietary Internal Data Moat (Months 4–9+)
* **Data Added:** Internal Financials/GL (Yardi/MRI), Rent Rolls & Tenant Schedules, Debt Schedules, Original IC Underwriting & Annual Budgets, ARGUS Enterprise Exports, Self-Storage PMS (unit-level street/in-place rates & move-outs), Senior Living Operator EHR/census/labor feeds.
* **Firm-Differentiating Capabilities Unlocked:**
  * Portfolio-wide **Debt Refinancing Cliff & Covenant Breach Radar**.
  * **Hierarchical Beta-vs-Alpha Decomposition** across every property, fund, and JV operator.
  * **Self-Storage ECRI & Street-Rate Elasticity Engine** (direct NOI expansion).
  * **IC Underwriting Bias Audit & ARGUS Reality-Check Engine** (probabilistic Cash-Flow-at-Risk).

---

## 4. Anti-Clutter Operating Rules

To prevent this repository and our analytics function from turning into a graveyard of unused notebooks and confusing dashboards:

1. **Decision Brief First, Code Second:** No model enters `models/` without a 1-page decision charter stating: *Decision Owner, Cadence, Benchmark/Baseline, Failure Mode, and Dollar Lever.*
2. **Walk-Forward Validation Only:** Never evaluate a real estate time-series or panel model with random K-fold cross-validation. Every model must pass expanding-window out-of-time backtests with an embargo gap (`src/pere_analytics/quant/validation.py`).
3. **One Source of Truth (Gold Layer):** Python/SQL pipelines write calibrated outputs with confidence intervals to `data/04_gold/` (or Snowflake `GOLD_*` tables). Tableau, Power BI, and HTML web apps **never re-implement model math**.
4. **Action Thresholds Over Vanity Metrics:** Every visual highlights *Red / Amber / Opportunity* assets and recommended interventions, not 40 unfiltered KPI tiles.
5. **Explainability Is Mandatory for IC Adoption:** Portfolio managers and Investment Committees will not deploy \$500M on an unexplainable black box. Every model ships with feature attribution (SHAP / variance decomposition / scenario drivers) in real estate terminology (cap rate bps, NOI %, DSCR, months of supply).
