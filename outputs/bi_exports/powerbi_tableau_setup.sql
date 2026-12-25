-- Power BI / Tableau Gold Layer Semantic Views (Snowflake & DuckDB Compatible)
--
-- Design Principle: Never duplicate statistical or ML math inside DAX or Tableau
-- calculated fields. Point Power BI / Tableau directly at these GOLD views (or
-- data/04_gold/pere_analytics.duckdb) with Fund/Region Row-Level Security applied.

-- 1. Executive Action Queue (Top Landmines & Alpha Opportunities across all 14 models)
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

-- 3. JV Operator True Alpha vs. Market Beta Attribution Scorecard (MixedLM + Empirical Bayes)
CREATE OR REPLACE VIEW GOLD_OPERATOR_ALPHA_SCORECARD AS
SELECT
    operator_id,
    operator_name,
    n_properties,
    total_gav_usd,
    raw_noi_ann_pct,
    beta_ann_pct,
    mixedlm_re_ann_bps,
    eb_alpha_ann_bps,
    eb_alpha_p10_bps,
    eb_alpha_p90_bps,
    credible_alpha_flag
FROM dim_operator_alpha
ORDER BY eb_alpha_ann_bps DESC;

-- 4. External CMBS Distressed Acquisition Sourcing Pipeline (Good RE + Broken Capital Stack)
CREATE OR REPLACE VIEW GOLD_CMBS_DISTRESSED_SOURCING AS
SELECT
    cmbs_loan_id,
    property_name,
    sector,
    metro_name,
    maturity_year,
    loan_balance_usd,
    est_property_value_usd,
    in_place_debt_yield,
    refi_gap_usd,
    refi_gap_pct,
    special_servicing_flag,
    pred_fwd_4q_rent_yoy,
    sourcing_quadrant,
    conviction_score,
    est_basis_discount_usd,
    risk_tier
FROM fact_cmbs_distressed_sourcing
ORDER BY conviction_score DESC;

-- 5. NCREIF ODCE Brinson-Fachler Fund Attribution (Allocation vs. Selection vs. Shadow Lead)
CREATE OR REPLACE VIEW GOLD_NCREIF_BRINSON_ATTRIBUTION AS
SELECT
    fund_id,
    gav_usd,
    portfolio_ret_4q_pct,
    ncreif_benchmark_4q_pct,
    active_excess_bps,
    allocation_effect_bps,
    selection_effect_bps,
    interaction_effect_bps,
    shadow_clearing_lead_bps
FROM fact_ncreif_fund_attribution
ORDER BY active_excess_bps DESC;

-- 6. Senior Living 2Q-Ahead Operator Distress & SHAP Driver Watchlist
CREATE OR REPLACE VIEW GOLD_SENIOR_LIVING_WATCHLIST AS
SELECT
    property_master_id,
    property_name,
    operator_name,
    metro_name,
    gav_usd,
    distress_prob_2q,
    current_coverage,
    agency_labor_pct,
    rn_turnover_pct,
    cms_stars,
    cms_deficiencies,
    top_shap_driver,
    value_at_risk_usd,
    risk_tier
FROM fact_senior_living_distress
ORDER BY distress_prob_2q DESC;
