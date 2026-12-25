# Visual Delivery & Decision Intelligence Strategy (Power BI vs. Tableau vs. HTML Apps)

> **Core Problem to Eliminate:** Most real estate firms drown executives in cluttered, slow BI tabs full of backward-looking bar charts—while Investment Committees still make \$200M decisions off static PowerPoint screenshots. Here is how we deploy **Power BI / Tableau** and **Interactive HTML Web Apps** together without overlap or clutter.

---

## 1. One Gold Layer, Three Delivery Channels

All predictive models run in reproducible Python/SQL pipelines and write standardized outputs (`ModelPredictionOutput`, risk flags, scenario tables, attribution cubes) to **`data/04_gold/`** (Snowflake `GOLD_*` views in production).

| Channel | Best Used For | Primary Audience | Cadence & Governance |
| :--- | :--- | :--- | :--- |
| **Power BI / Tableau** | **Recurring Operational Monitoring & Governed Scorecards** — Portfolio Watchlist, Debt Covenant Tracker, Quarterly Fund Beta-vs-Alpha Attribution, Budget vs. Actual Drift, Operator Scorecards | Asset Managers, Fund Controllers, Regional VPs, Executive Leadership | Weekly / Monthly / Quarterly refresh directly from Snowflake `GOLD_*` views with Row-Level Security (RLS by Fund/Region) |
| **Interactive HTML Web Apps** | **High-Conviction Decision Simulators & Executive Storytelling** — IC Scenario Stress Testers (rates × cap rate × NOI), Geospatial Submarket Supply-Wave Maps, Self-Storage ECRI Revenue Simulators, Interactive Shadow-NAV Explorers | CIO, Investment Committee, Acquisitions, Portfolio Strategy, LP Advisory | Instant zero-install interactive HTML briefs (`outputs/web_apps/`) or hosted internal app; fast iteration, custom UX that BI tools cannot build cleanly |
| **Reproducible IC Memo Exhibits** | **Board / Investment Committee Packs** — Standardized, audit-trailed PDF/PNG/HTML exhibits ("Underwriting Reality Check Card", "Refi Stress Distribution", "Submarket Supply Clock") | Investment Committee, Risk Committee, External LPs | Per-deal / Quarterly; version-locked to exact model run ID & data snapshot |

---

## 2. Decision Matrix: Where Each Flagship Model Lives

| Flagship Model | Power BI / Tableau View | Interactive HTML Web App |
| :--- | :--- | :--- |
| **1.1 Debt Maturity Wall & Refi Cliff** | Quarterly Loan Watchlist & Covenant Breach table (filter by Fund, Lender, Maturity Year) | Interactive **Rate / Cap-Rate / NOI Stress Simulator** showing real-time equity cure & DSCR cliffs |
| **1.2 Senior Living Operator Distress** | Monthly Operator & Facility Red/Amber/Green Scorecard (CMS + EBITDAR + Agency Labor) | Geospatial **Facility & Local RN-Wage / Demographic Risk Explorer** |
| **1.3 Tenant Rollover & Credit** | Lease Expiration Stack & Top-25 Tenant Concentration Monitor | Deal-level **Renewal vs. Downtime Cash Flow Simulator** |
| **1.4 OpEx & Insurance Drift** | Line-item Budget Variance & Outlier Table for Tax Appeal / Insurance Teams | — *(BI is sufficient; don't build redundant web apps!)* |
| **1.5 Appraisal Lag / Shadow NAV** | Quarterly Appraisal vs. Shadow-NAV Variance Summary by Fund | Interactive **Public-to-Private Desmoothing & Cap-Rate Regime Explorer** |
| **2.1 Submarket Supply-Wave Nowcaster** | Top/Bottom 25 Submarkets Ranked Table | **Interactive Geospatial Supply-Clock & Rent Inflection Map** |
| **2.2 Hierarchical Beta vs. Alpha** | Quarterly Fund & Operator Attribution Scorecard | **Interactive Operator Quadrant & Credible-Interval Diagnostic** |
| **3.1 Self-Storage ECRI Engine** | Monthly ECRI Realized Revenue Lift & Churn Monitoring (A/B test tracker) | **Interactive Rate-Elasticity & Net Revenue Sandbox** for Revenue Mgmt |
| **4.1 IC Underwriting Bias Audit** | Annual Vintage & Deal-Team Calibration Scorecard | **Pre-IC Deal Reality-Check Card** (auto-scores new ARGUS inputs vs. history) |

---

## 3. Five Anti-Clutter Visual Rules

Every dashboard or web app shipped from this repository must obey five strict design rules:

1. **Lead with the Headline Decision, Never the Data Dump:** Every top-of-page banner answers *"What needs attention today and how many dollars/bps are at stake?"* before showing any table or chart.
2. **Exception-Based Design (Show the 10% That Matters):** On a \$150B portfolio with thousands of properties, never force executives to hunt through 500 rows. Default views surface **Top Landmines (Red/Amber)** and **Top Alpha Opportunities (Green)** with drill-through on click.
3. **Always Show Benchmarks & Uncertainty:** Never plot raw property NOI without its submarket peer benchmark; never plot a point forecast without its 80%/90% prediction interval or stress scenario band.
4. **Action Column Built In:** Every watchlist table includes an explicit **Driver** (e.g., *"SOFR cap expires Q3; DY drops to 7.4%"*) and **Recommended Action** (*"Initiate refi / hedge review"*).
5. **No Duplicate Math in Visual Layers:** DAX formulas in Power BI and calculated fields in Tableau should do simple aggregations only. All econometric, survival, desmoothing, and uplift calculations live exclusively in version-controlled Python/SQL pipelines under `src/` and `models/`.
