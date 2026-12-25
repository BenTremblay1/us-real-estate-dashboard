-- Power BI / Tableau Gold Layer Semantic Views (Snowflake & DuckDB Compatible)
--
-- Design Principle: Never duplicate statistical or ML math inside DAX or Tableau
-- calculated fields. Point Power BI / Tableau directly at these GOLD views (or the
-- generated CSV/Parquet files in outputs/bi_exports/) with Fund/Region RLS applied.

-- 1. Executive Action Queue (Top Landmines & Alpha Opportunities across all 12 models)
CREATE OR REPLACE VIEW GOLD_EXECUTIVE_ACTION_QUEUE AS
SELECT
    s.run_id,
    s.as_of_date,
    s.pillar,
    s.model_id,
    s.risk_tier,
    s.entity_type,
    s.entity_id,
    s.entity_name,
    COALESCE(s.fund_id, p.fund_id) AS fund_id,
    COALESCE(s.sector, p.sector) AS sector,
    p.metro_name,
    p.gav_usd,
    s.metric_name,
    s.point_estimate,
    s.lower_bound_p10,
    s.upper_bound_p90,
    s.benchmark_value,
    s.alpha_or_gap,
    s.estimated_dollar_impact,
    s.primary_driver,
    s.recommended_action
FROM fact_gold_signals s
LEFT JOIN dim_property p
    ON s.entity_type = 'property'
   AND s.entity_id = p.property_master_id
WHERE s.risk_tier IN ('red', 'amber', 'opportunity');

-- 2. Capital Markets Debt Maturity Wall Watchlist (Power BI / Tableau RLS by fund_id)
CREATE OR REPLACE VIEW GOLD_DEBT_MATURITY_WATCHLIST AS
SELECT
    d.loan_id,
    d.fund_id,
    d.property_name,
    d.sector,
    d.metro_name,
    d.lender_name,
    d.maturity_year,
    d.maturity_date,
    d.is_floating,
    d.cap_expiring_12m,
    d.principal_balance_usd,
    d.p_cash_in_refi,
    d.expected_equity_cure_usd,
    d.p90_equity_cure_usd,
    d.stressed_dscr_p50,
    d.stressed_dy_p50,
    d.stressed_ltv_p50,
    d.binding_constraint,
    d.risk_tier
FROM fact_debt_maturity_cliff d
ORDER BY d.expected_equity_cure_usd DESC;

-- 3. JV Operator True Alpha vs. Market Beta Attribution Scorecard
CREATE OR REPLACE VIEW GOLD_OPERATOR_ALPHA_SCORECARD AS
SELECT
    operator_id,
    operator_name,
    n_properties,
    total_gav_usd,
    raw_noi_ann_pct,
    beta_ann_pct,
    eb_alpha_ann_bps,
    eb_alpha_p10_bps,
    eb_alpha_p90_bps,
    credible_alpha_flag
FROM dim_operator_alpha
ORDER BY eb_alpha_ann_bps DESC;
