# Model Framing Playbook & Catalog (Beyond Textbook Regression & Classification)

> **Why this document exists:** Classically trained ML practitioners know how to fit OLS, Logistic Regression, Random Forests, and XGBoost. Yet in institutional commercial real estate private equity (PERE), textbook framing fails because real estate data is **low-frequency, spatially correlated, appraisal-smoothed, regime-dependent, and negatively skewed**. This guide bridges classical ML training to **high-value institutional PERE predictive modeling**.

---

## 1. Why Classic Regression & Classification Struggles in PERE

| Classic ML Instinct | Why It Fails at a \$150B PERE Firm | Institutional PERE Reframing |
| :--- | :--- | :--- |
| **"Predict property value or cap rate with XGBoost"** | Nobody buys or sells a \$150M industrial asset because a point regression says \$154M. Cross-sectional AVMs absorb noise and miss regime shifts. | **Nowcast unsmoothed value divergence ("Shadow NAV vs. Appraisal")** and **predict forward 4–8Q excess return vs. NCREIF sector/MSA benchmark**. |
| **"Classify distressed vs. healthy assets (0/1)"** | Static binary labels ignore *time-to-event* and right-censoring (an asset that hasn't defaulted yet might default in 9 months when its SOFR cap expires). | **Survival / Hazard Modeling (Cox PH, Discrete-Time Hazard, Competing Risks)** estimating probability of breach/move-out/non-renewal across horizons $t+1\ldots t+8$ quarters. |
| **"Train one pooled regression across all assets"** | Confuses *market beta* with *asset/operator alpha* (e.g., praising a mediocre Phoenix operator in 2021 or firing a great San Francisco manager in 2023). | **Hierarchical Bayesian / Mixed-Effects Panel Models** with partial pooling across `Sector -> MSA -> Submarket -> Operator -> Asset`. |
| **"Predict next quarter's NCREIF return from last quarter's NCREIF return"** | NCREIF is appraisal-smoothed (AR(1) lag $\alpha \approx 0.6\text{–}0.8$). Fitting directly on raw NCREIF just models appraiser inertia, not real market clearing prices. | **Geltner Desmoothing + State-Space / MIDAS Nowcasting** anchored on fast-moving signals (Public REITs, CompStak effective rents, CMBS spreads, SLOOS). |
| **"Predict whether a self-storage customer moves out"** | Predicting high churn risk doesn't tell you *what rate increase to send*. High-risk customers might leave anyway; low-risk customers might still churn if pushed +20%. | **Causal Uplift / Price-Elasticity Modeling** estimating incremental move-out hazard per +100 bps of ECRI to optimize *net revenue*, not raw churn accuracy. |
| **"Run random 5-fold CV and report $R^2$"** | Massive temporal and spatial leakage! Random splits let future macro shocks leak into training folds and adjacent properties in the same submarket contaminate validation. | **Expanding-Window Walk-Forward Backtests with Embargo Gaps** + **Spatial Block CV** + **Decision-Metric Evaluation** (bps saved, calibration error, top-decile lift). |

---

## 2. The 12 Flagship Predictive Models (Decision-First Catalog)

Each model is tied to a specific **Pillar**, **Fund Vertical**, **Data Phase**, **Modeling Paradigm**, and **Concrete Business Action**.

---

### PILLAR 1: LANDMINE RADAR (Downside Avoidance & Early Warning)

#### Model 1.1 — Debt Maturity Wall & Refinancing Cliff Radar
* **Fund Verticals:** All Funds (Diversified, Self-Storage, Healthcare/Senior Living)
* **Data Readiness:** Phase 1 (Macro rates/spreads) → Phase 2 (Moody's/Trepp CMBS comps) → Phase 3 (Internal debt schedule + NOI forecasts)
* **Decision Owner:** Capital Markets / Portfolio Management (Quarterly & Pre-Refi 24-Month Horizon)
* **Classic Trap:** Simple static DSCR spreadsheet (`NOI / Current Debt Service`). Misses expiring SOFR rate caps, simultaneous cap-rate expansion + NOI softness, and lender pullbacks.
* **High-Value Framing:** **Monte Carlo Cash-Flow-at-Risk (CFaR) + Discrete-Time Refi Hazard Model**. Simulates joint forward paths of SOFR/10Y Treasury, credit spreads (SLOOS tightening), projected property NOI, and exit cap rates to output:
  1. `P(Cash-In Refi Required)` within 12/24 months
  2. `Expected Equity Cure ($M)` at 50th / 90th / 95th percentile stress
  3. `Refinancing Debt Yield Gap (bps)`
* **Action Driven:** Lock hedges early, initiate proactive lender workouts 18 months ahead, reserve fund liquidity, or sell vulnerable assets before forced-sale windows. *(Bonus in Phase 2: Run the exact same engine on external CMBS maturity walls to source off-market distressed acquisitions!)*

#### Model 1.2 — Senior Living Operator, Staffing & Regulatory Distress Early Warning
* **Fund Verticals:** Healthcare / Senior Living (IL, AL, MC, SNF)
* **Data Readiness:** **Phase 1 Ready Today** (CMS PBJ staffing, Care Compare deficiencies, BLS RN wage inflation) → Phase 3 (+ internal operator P&L, EBITDAR coverage, agency labor %, resident move-in velocity)
* **Decision Owner:** Healthcare Asset Management / JV Oversight (Monthly / Quarterly)
* **Classic Trap:** Waiting for quarterly operator financials to show EBITDAR coverage dropping below 1.10x (by then occupancy has already spiraled and reputation is damaged).
* **High-Value Framing:** **Leading-Indicator Panel Anomaly + Discrete-Time Distress Hazard Model**. Tracks high-frequency operational precursors—nursing turnover spikes, agency/contract staffing ratio jumps, CMS deficiency citations, RN wage-to-rate spread, and falling tour-to-move-in conversion—to predict **EBITDAR margin compression > 300 bps or coverage breach 2–3 quarters ahead**.
* **Action Driven:** Intervene early with operator turnaround teams, renegotiate management fees, restructure JV waterfalls, or transition management to higher-alpha operators before occupancy death spirals occur.

#### Model 1.3 — Tenant Rollover, Credit & Submarket Concession Shock Model
* **Fund Verticals:** Diversified CRE (Office, Industrial, Retail, MOB)
* **Data Readiness:** Phase 2 (CompStak executed concessions/TI + Moody's EDF) → Phase 3 (+ Internal rent roll, lease expiration stack, tenant financials)
* **Decision Owner:** Asset Management & Leasing Teams (Quarterly)
* **Classic Trap:** Static ARGUS assumptions (e.g., flat 65% renewal probability and 6 months downtime across every expiring lease regardless of mark-to-market spread or tenant health).
* **High-Value Framing:** **Competing-Risks Survival Model** (Outcomes: *Renew Full Space*, *Renew & Downsize*, *Vacate / Default*) conditioned on: in-place vs. CompStak net-effective market rent gap, submarket availability overhang, tenant credit risk (EDF / sector employment), space obsolescence (building age/amenities), and WALT cliff clustering.
* **Action Driven:** Prioritize blend-and-extend negotiations 18–24 months before expiry, budget realistic TI/LC reserves, and flag "silent vacancy" (tenants paying rent while dark/subleasing).

#### Model 1.4 — OpEx Blowout & Insurance / Tax Drift Detector
* **Fund Verticals:** All Funds
* **Data Readiness:** Phase 1 (FEMA climate/hazard, local CPI, construction PPI) → Phase 3 (+ Internal GL line-item OpEx, budgets, property tax assessments)
* **Decision Owner:** Asset Management / Portfolio Operations (Quarterly / Annual Budget Cycle)
* **Classic Trap:** Forecasting OpEx at a flat `CPI + 50 bps` (3% rule of thumb) while coastal/Sunbelt property insurance surges 20–40% and county reassessments lag sales prices by 1–2 years.
* **High-Value Framing:** **Quantile Regression & Conformal Prediction Interval Anomaly Detector** by OpEx line item (Insurance, Real Estate Taxes, Payroll/Agency Labor, Utilities, R&M). Predicts expected peer-cohort expense trajectory and flags properties drifting above the 85th/90th percentile.
* **Action Driven:** Target property tax appeals with highest ROI, bundle portfolio-wide captive/umbrella insurance renewals, and reprice acquisitions where underwriting understates insurance/tax run-rates.

#### Model 1.5 — Appraisal Lag & Stale Valuation ("Shadow NAV") Detector
* **Fund Verticals:** All Funds (especially Open-End Core / ODCE-benchmarked vehicles)
* **Data Readiness:** Phase 1 (Public REITs + FRED rates/spreads) → Phase 2 (+ NCREIF NPI/ODCE + CoStar cap rates + CompStak) → Phase 3 (+ Internal quarterly appraisals & ARGUS exit caps)
* **Decision Owner:** Valuations Committee / Portfolio Management / Fund Raising (Quarterly)
* **Classic Trap:** Treating third-party quarterly appraisals as mark-to-market reality. Appraisals rely on backward-looking comps, creating 2–4 quarters of smoothing and delayed write-downs/write-ups.
* **High-Value Framing:** **Geltner Desmoothing + State-Space / Kalman Filter Nowcaster** fusing REIT implied cap rates (PLD, EQR, PSA, EXR, WELL, VTR, BXP, SPG), executed lease spreads, debt spreads, and transaction volume to estimate **Un-smoothed Shadow NAV and Implied Mark-to-Market Cap Rate** per sector/MSA/asset.
* **Action Driven:** Identify stale appraisal outliers prior to disposition, manage open-end fund redemption/contribution queue fairness, and exploit private-vs-public pricing dislocations.

---

### PILLAR 2: ALPHA DISCOVERY (Mispricing, Market Timing & Relative Value)

#### Model 2.1 — Submarket Supply-Wave & Effective Rent Inflection Nowcaster
* **Fund Verticals:** All Funds (Multifamily, Industrial, Self-Storage, Senior Living)
* **Data Readiness:** Phase 1 (Census Building Permits + BLS QCEW jobs + Zillow) → Phase 2 (+ CoStar under-construction/deliveries + CompStak concessions + NIC MAP / Radius+)
* **Decision Owner:** Acquisitions / Research & Strategy (Quarterly)
* **Classic Trap:** Buying into markets with the highest *trailing* 12-month rent growth (right as record deliveries peak) and avoiding markets with negative trailing rent growth (right as construction starts collapse to zero).
* **High-Value Framing:** **Distributed-Lag Panel Forecasting Model** predicting **forward 4-to-12 quarter Net Effective Rent Growth and Occupancy Absorption** from *supply pipeline overhang* (under-construction % of stock, permit collapse inflection), *demand velocity* (sector-specific QCEW payrolls, demographic cohorts), and *concession lead indicators*.
* **Action Driven:** Pinpoint "trough-before-reacceleration" submarkets 2–4 quarters ahead of NCREIF consensus—deploying Value-Add/Core+ capital into supply-starved vintages while avoiding overbuilt corridors.

#### Model 2.2 — Hierarchical Market-Beta vs. Asset/Operator-Alpha Decomposer
* **Fund Verticals:** All Funds (massive value across thousands of assets & external JV operators)
* **Data Readiness:** Phase 2 (NCREIF / CoStar submarket benchmarks) → Phase 3 (+ Internal property NOI, occupancy, leasing velocity, operator tags)
* **Decision Owner:** CIO / Head of Asset Management / JV Oversight (Quarterly)
* **Classic Trap:** Ranking assets or operators on raw NOI growth or raw IRR. Raw rankings conflate luck (being in Austin Industrial in 2021) with skill (outperforming exact submarket peers).
* **High-Value Framing:** **Hierarchical Bayesian / Linear Mixed-Effects Panel Model** decomposing each asset's quarterly NOI growth and total return:
  $$r_{i,t} = \mu_t^{\text{macro}} + \beta_{\text{sector},t} + \gamma_{\text{submarket},t} + \delta_{\text{class/vintage}} + \underbrace{\theta_{\text{operator}} + \alpha_{\text{asset}}}_{\text{True Alpha}} + \epsilon_{i,t}$$
  Partial pooling shrinks noisy single-asset estimates toward group priors so we only flag *statistically credible* alpha or underperformance.
* **Action Driven:** Reward and scale capital with genuinely high-alpha JV operators (especially in Senior Living & Storage), diagnose true asset-specific issues early, and clean up attribution for LP reporting.

#### Model 2.3 — Cross-Sector Rotation & Relative-Value Capital Allocation Engine
* **Fund Verticals:** Firm-wide / Diversified Multi-Sector Funds & New Fund Sizing
* **Data Readiness:** Phase 1 (Macro, REITs, Demographics) → Phase 2 (+ NCREIF NPI/ODCE, CoStar cap rates & replacement cost)
* **Decision Owner:** Investment Committee / CIO (Semi-Annual / Annual Strategy)
* **Classic Trap:** Static strategic weights or extrapolating 5-year historical NCREIF Sharpe ratios (which understate volatility due to appraisal smoothing!).
* **High-Value Framing:** **Desmoothed Risk-Adjusted Excess Return & Regime Allocation Model**. Computes unsmoothed volatilities/correlations, cap-rate-to-Treasury/BAA spreads, discount-to-replacement-cost, and structural demographic tailwinds (e.g., 80+ senior wave for Senior Living vs. e-commerce/nearshoring for Industrial vs. housing lock-in for Multifamily/Storage) to score forward 3–5 year risk-adjusted alpha by sector × metro tier.
* **Action Driven:** Dynamically tilt acquisitions, dispositions, and development pacing across sectors and geographies.

---

### PILLAR 3: OPERATIONAL LEVERS (Causal Value Creation)

#### Model 3.1 — Self-Storage ECRI & Street-Rate Elasticity Engine
* **Fund Verticals:** Self-Storage Alternative Fund
* **Data Readiness:** Phase 1 (Local housing turnover, Zillow, Census mobility) → Phase 2 (+ Radius+/TractIQ 3-mile supply SF/capita & competitor street rates) → Phase 3 (+ Internal PMS unit-level rent roll, ECRI history, move-in/move-out logs)
* **Decision Owner:** Self-Storage Revenue Management (Weekly / Monthly)
* **Classic Trap:** Applying blanket 8–10% annual ECRIs (Existing Customer Rate Increases) across all tenants, causing avoidable churn among price-sensitive customers while leaving huge revenue on the table with inelastic long-tenure tenants.
* **High-Value Framing:** **Causal Uplift + Discrete-Time Move-Out Hazard Elasticity Model**. Estimates customer-level incremental move-out probability $\Delta h(u, \Delta p)$ as a function of proposed rate hike $\Delta p$, tenure, unit size/climate type, gap to local street rate, local 3-mile SF/capita supply, and seasonal moving velocity—then optimizes $\Delta p^*$ to maximize 12-month Expected Net Revenue:
  $$\max_{\Delta p} \; (r_0 + \Delta p)\cdot S_{12}(\Delta p) + r_{\text{re-let}} \cdot \big(1 - S_{12}(\Delta p)\big) - c_{\text{turn}}$$
* **Action Driven:** Automated weekly ECRI & street-rate recommendations by facility/unit class, tested via randomized holdout/A-B facilities to prove exact NOI lift!

#### Model 3.2 — Senior Living Acuity, Care-Fee Capture & Labor Margin Optimizer
* **Fund Verticals:** Healthcare / Senior Living Fund
* **Data Readiness:** Phase 1 (CMS PBJ staffing norms, BLS nurse/aide wages) → Phase 3 (+ Operator EHR care assessments, resident move-in/out logs, payroll/agency hours, billing)
* **Decision Owner:** Senior Living Asset Management & Operators (Monthly)
* **Classic Trap:** Focusing solely on headline physical occupancy (%) while ignoring revenue-per-occupied-unit (RevPOR) leakage (unbilled acuity increases) and overtime/agency staffing cliffs when occupancy crosses staffing-ratio thresholds.
* **High-Value Framing:** **Resident Length-of-Stay Survival + Margin-per-Resident-Day Optimization**. Models resident acuity progression, care-assessment billing capture vs. peer norms, and non-linear staffing cost curves (step functions in nurse ratios & agency overtime) to maximize **EBITDAR per occupied unit**, not just headcount occupancy.
* **Action Driven:** Capture unbilled care revenue, right-size move-in concessions vs. rate integrity, and schedule staffing transitions ahead of census step-changes.

#### Model 3.3 — Value-Add CapEx & Renovation ROI Uplift Model
* **Fund Verticals:** Diversified Value-Add (Multifamily, Retail, Office) + Storage Conversions + Senior Living Refreshes
* **Data Readiness:** Phase 2 (CoStar / CompStak peer comps) → Phase 3 (+ Internal CapEx spend by project/unit + pre/post achieved rents & downtime)
* **Decision Owner:** Asset Management & Development/CapEx Teams (Project Approval & Quarterly Post-Mortem)
* **Classic Trap:** Crediting a \$18k apartment renovation for a +\$250/mo rent increase when unrenovated comparable units in the same submarket went up +\$170/mo purely from market rent growth (true causal lift = only \$80/mo → negative NPV!).
* **High-Value Framing:** **Causal Difference-in-Differences / Synthetic Control Uplift Model**. Compares renovated units/properties against matched unrenovated controls in the exact same building/submarket/time window to isolate **true incremental rent premium, downtime cost, and realized Yield-on-Cost**.
* **Action Driven:** Stop low-ROI CapEx scopes mid-flight, reallocate renovation capital to unit types/submarkets with proven >15% causal YoC.

---

### PILLAR 4: UNDERWRITING CALIBRATION (Institutional Feedback Loop)

#### Model 4.1 — IC Underwriting Bias Audit & ARGUS Reality-Check Engine
* **Fund Verticals:** All Funds (Acquisitions, Valuations, IC Governance)
* **Data Readiness:** Phase 3 (Historical IC underwriting models, annual budgets, ARGUS Enterprise DCF exports, realized Yardi actuals) + Phase 2 (CoStar/NCREIF market actuals to separate macro surprise from underwriting bias)
* **Decision Owner:** Investment Committee / Chief Investment Officer / Head of Valuations (Every New IC Deal + Annual Portfolio Review)
* **Classic Trap:** Treating deterministic ARGUS 10-year DCFs as truth without ever systematically backtesting how accurate past firm assumptions were—leading to repeated hockey-stick Year 2–3 rent growth, understated CapEx/TI, and overly tight exit cap rates.
* **High-Value Framing:** **Residual Decomposition + Probabilistic Cash-Flow-at-Risk (CFaR) Calibration**.
  1. Decomposes historical `Actual − Underwritten` variance across vintages, sectors, and deal teams into *Unforeseeable Macro Shock* vs. *Systematic Internal Bias*.
  2. Auto-scores every new IC deal's ARGUS inputs against empirical historical distributions (flagging e.g. "Assumed Year-2 rent growth is at the 94th percentile of historical submarket outcomes").
  3. Converts deterministic ARGUS cash flows into **calibrated P10 / P50 / P90 IRR and Equity Multiple distributions**.
* **Action Driven:** Immediate IC pre-screen "BS Detector" on new acquisitions and annual budget sanity check across the entire \$150B portfolio.

---

## 3. Recommended Prioritization (High Value × Low Friction First)

If we execute sequentially with discipline, start with these **4 High-Impact Flagships**:

1. **Today (Phase 1 Public Data):** **Model 1.5 (Shadow NAV / Public-to-Private Lead-Lag)** + **Model 1.2 Lite (Free CMS Senior Living Staffing & Demographic Risk Atlas)** + **Model 2.1 Lite (Permits + QCEW Supply/Demand Inflection Tracker)**.
2. **As Soon As Vendor Feeds Land (Phase 2):** Upgrade **Model 2.1 (Submarket Supply-Wave & Effective Rent Nowcaster)** and launch **Model 1.1 External (CMBS Maturity Wall Distress Radar)**.
3. **First Internal Blend (Phase 3A):** **Model 1.1 Internal (Debt Maturity Cliff Radar)** + **Model 4.1 (IC Underwriting & Budget Drift Audit)** — fastest firm-wide executive impact!
4. **Operating Alpha Showcase (Phase 3B):** **Model 3.1 (Self-Storage ECRI Elasticity)** — easiest place to run controlled A/B pilots and prove hard, indisputable P&L dollars inside 90 days!
