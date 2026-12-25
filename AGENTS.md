# Agent Instructions — Institutional PERE Predictive Analytics Platform

## 1. Platform Context
This repository is the predictive analytics and decision-intelligence workspace for a **~\$150B AUM Private Equity Real Estate (PERE) Asset Management firm** managing:
- **Diversified CRE Funds** (Core, Core-Plus, Value-Add across Multifamily, Industrial, Retail, Office)
- **Alternative Specialty Funds** (**Self-Storage** and **Healthcare / Senior Living**)

## 2. Core Modeling & Engineering Principles
Always adhere to these standards before writing pipelines, models, or visuals:
1. **Decision-First Framing:** Never build generic cross-sectional "predict property price" models. Frame every model around one of the 4 pillars in `docs/02_model_framing_catalog.md`:
   - `01_landmine_radar` (Downside avoidance: refi cliffs, operator distress, tenant rollover, OpEx blowouts, stale appraisals)
   - `02_alpha_discovery` (Market timing & mispricing: supply-wave inflections, hierarchical beta-vs-alpha, sector rotation)
   - `03_operational_levers` (Causal uplift: Self-Storage ECRI elasticity, Senior Living care/labor margin, CapEx ROI)
   - `04_underwriting_calibration` (IC bias audits, ARGUS reality checks, probabilistic Cash-Flow-at-Risk)
2. **Prevent Leakage & Appraisal-Lag Traps:**
   - Every time-series and panel dataset must track both `period_end_date` and `available_date` (point-in-time joins only).
   - Never use random K-fold CV on temporal/panel real estate data; always use expanding-window walk-forward validation with embargo gaps (`pere_analytics.quant.validation`).
   - Always account for appraisal smoothing when modeling NCREIF or third-party appraisal indices (`pere_analytics.quant.desmoothing`).
3. **Single Gold Output Contract:** All models emit standardized `GoldPredictionSignal` records (`src/pere_analytics/schemas/contracts.py`) into `data/04_gold/` (or Snowflake `GOLD_*` views). Never duplicate modeling logic inside Power BI DAX, Tableau calculated fields, or HTML JavaScript.
4. **Data Security & Hygiene:** Never commit raw internal firm financials, tenant rent rolls, ARGUS exports, or licensed vendor data (NCREIF, CoStar, CompStak, Moody's) into Git. Raw/staged/gold data folders are gitignored by design.
5. **Anti-Clutter Standard:** Keep folders lean, modular, and readable. Prefer one crisp, explainable, action-oriented output over ten sprawling views.
