# Power BI & Tableau 5-Minute Integration Playbook

## 1. Zero-Friction Local Preview (Today)
1. Run `python3 pipelines/run_all.py` followed by `python3 pipelines/build_warehouse_db.py`.
2. **Power BI Desktop:**
   - Import CSVs from `outputs/bi_exports/` (or connect to `data/04_gold/pere_analytics.duckdb` via the DuckDB ODBC driver).
   - Import the institutional visual theme: **View → Themes → Browse for themes →** [`powerbi_executive_theme.json`](powerbi_executive_theme.json).
   - Paste measures from [`powerbi_dax_measures.dax`](powerbi_dax_measures.dax) into a dedicated `_KPI_Measures` table.
   - Star-schema relationships: link `dim_property[property_master_id]` (1) → `fact_*[property_master_id]` (*); link `dim_operator_alpha[operator_id]` (1) → `fact_senior_living_distress[operator_id]` (*).
3. **Tableau Desktop / Server:**
   - Connect directly to `data/04_gold/pere_analytics.duckdb` (JDBC/ODBC) or folder `outputs/bi_exports/`.
   - Use the pre-built views (`GOLD_EXECUTIVE_ACTION_QUEUE`, `GOLD_DEBT_MATURITY_WATCHLIST`, `GOLD_OPERATOR_ALPHA_SCORECARD`, `GOLD_CMBS_DISTRESSED_SOURCING`, `GOLD_NCREIF_BRINSON_ATTRIBUTION`, `GOLD_SENIOR_LIVING_WATCHLIST`).

## 2. Production Enterprise Snowflake Wiring
1. Run [`powerbi_tableau_setup.sql`](powerbi_tableau_setup.sql) inside `PERE_ANALYTICS_DB.GOLD`.
2. Apply Fund-level Row-Level Security (RLS) on `fund_id` so Core ODCE, Self-Storage, and Healthcare PMs see only their authorized funds while CIO / Risk Committee see firm-wide totals.
3. Never build complex predictive math in DAX or Tableau calculated fields—all econometric, SHAP, survival, and Monte Carlo logic lives strictly in version-controlled Python under `models/`.
