"""Canonical data contracts for the PERE predictive analytics lakehouse.

Every public feed, vendor adapter (NCREIF, CoStar, CompStak, Moody's, CMS, Census),
and internal source (Yardi/MRI, ARGUS, Rent Roll, Debt Schedule, IC Archives,
Storage PMS, Senior Living EHR) maps into these validated schemas so downstream
models and BI/HTML outputs can swap synthetic data for live enterprise feeds with
zero model rewrites.
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum
from typing import Optional

from pydantic import BaseModel, Field, model_validator


class PropertySector(StrEnum):
    MULTIFAMILY = "multifamily"
    INDUSTRIAL = "industrial"
    OFFICE = "office"
    RETAIL = "retail"
    SELF_STORAGE = "self_storage"
    SENIOR_LIVING_IL = "senior_living_il"
    SENIOR_LIVING_AL_MC = "senior_living_al_mc"
    SKILLED_NURSING = "skilled_nursing"
    MEDICAL_OFFICE = "medical_office"


class FundStrategy(StrEnum):
    CORE = "core"
    CORE_PLUS = "core_plus"
    VALUE_ADD = "value_add"
    OPPORTUNISTIC = "opportunistic"
    ALT_SELF_STORAGE = "alt_self_storage"
    ALT_HEALTHCARE_SENIOR = "alt_healthcare_senior"


class ModelPillar(StrEnum):
    LANDMINE_RADAR = "01_landmine_radar"
    ALPHA_DISCOVERY = "02_alpha_discovery"
    OPERATIONAL_LEVERS = "03_operational_levers"
    UNDERWRITING_CALIBRATION = "04_underwriting_calibration"


class RiskTier(StrEnum):
    RED = "red"
    AMBER = "amber"
    GREEN = "green"
    OPPORTUNITY = "opportunity"


class PointInTimeRecord(BaseModel):
    """Base contract enforcing point-in-time discipline against look-ahead bias."""

    period_end_date: date = Field(..., description="Reporting period end date.")
    available_date: date = Field(
        ..., description="Date the figure became known to decision-makers."
    )

    @model_validator(mode="after")
    def _validate_point_in_time(self) -> "PointInTimeRecord":
        if self.available_date < self.period_end_date:
            raise ValueError(
                f"available_date ({self.available_date}) cannot precede "
                f"period_end_date ({self.period_end_date})."
            )
        return self


class PropertyMaster(BaseModel):
    """Canonical entity-resolution spine linking internal, vendor, and public records."""

    property_master_id: str = Field(..., min_length=1)
    property_name: str
    fund_id: str
    fund_strategy: FundStrategy
    sector: PropertySector
    metro_name: str = Field(default="Unknown Metro")
    cbsa_code: str = Field(..., description="5-digit OMB CBSA / MSA code.")
    submarket_id: Optional[str] = None
    census_tract_fips: Optional[str] = None
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    year_built: Optional[int] = Field(default=None, ge=1850, le=2035)
    asset_class: str = Field(default="A", description="A | B | C")
    gav_usd: float = Field(default=100_000_000.0, gt=0, description="Gross Asset Value ($).")
    net_rentable_sqft: Optional[float] = Field(default=None, gt=0)
    units_or_beds: Optional[int] = Field(default=None, gt=0)
    operator_id: Optional[str] = Field(
        default=None, description="External JV partner or operating manager ID."
    )
    operator_name: Optional[str] = None
    costar_property_id: Optional[str] = None
    cms_ccn: Optional[str] = Field(
        default=None, description="CMS Certification Number for Healthcare/SNF."
    )
    fema_hazard_score: float = Field(
        default=35.0, ge=0.0, le=100.0, description="Composite flood/wind/wildfire risk score."
    )


class FinancialPeriod(PointInTimeRecord):
    """Quarterly property financial actuals vs. budget (Yardi/MRI)."""

    property_master_id: str
    gross_potential_revenue: float = Field(..., ge=0)
    concessions_and_vacancy: float = Field(..., ge=0)
    effective_gross_income: float = Field(..., ge=0)
    opex_insurance: float = Field(default=0.0, ge=0)
    opex_property_tax: float = Field(default=0.0, ge=0)
    opex_payroll_and_agency: float = Field(default=0.0, ge=0)
    opex_other: float = Field(default=0.0, ge=0)
    noi_actual: float
    noi_budget: Optional[float] = None
    noi_underwritten: Optional[float] = None
    capex_spent: float = Field(default=0.0, ge=0)
    occupancy_rate: float = Field(default=0.92, ge=0.0, le=1.0)
    renovated_flag: bool = Field(default=False)

    @property
    def total_opex(self) -> float:
        return (
            self.opex_insurance
            + self.opex_property_tax
            + self.opex_payroll_and_agency
            + self.opex_other
        )


class DebtTranche(BaseModel):
    """Loan-level capital stack record powering the Debt Maturity Wall Radar."""

    loan_id: str
    property_master_id: str
    fund_id: str
    lender_name: str
    principal_balance: float = Field(..., gt=0)
    is_floating: bool
    coupon_or_spread_bps: float = Field(
        ...,
        description="Fixed coupon in bps if fixed; spread over SOFR in bps if floating.",
    )
    sofr_cap_strike_bps: Optional[float] = Field(default=None, ge=0)
    sofr_cap_expiry_date: Optional[date] = None
    maturity_date: date
    amortization_years: Optional[int] = Field(
        default=None, description="None indicates Interest-Only (IO)."
    )
    covenant_min_dscr: float = Field(default=1.20, gt=0)
    covenant_min_debt_yield: float = Field(default=0.08, gt=0, lt=1.0)
    covenant_max_ltv: float = Field(default=0.65, gt=0, lt=1.0)


class ArgusValuationSnapshot(PointInTimeRecord):
    """ARGUS Enterprise DCF & third-party appraisal assumptions for calibration."""

    property_master_id: str
    appraised_value: float = Field(..., gt=0)
    going_in_cap_rate: float = Field(..., gt=0, lt=0.25)
    exit_cap_rate: float = Field(..., gt=0, lt=0.25)
    discount_rate: float = Field(..., gt=0, lt=0.35)
    assumed_market_rent_growth_yr1: float
    assumed_opex_growth_yr1: float
    assumed_renewal_prob: float = Field(..., ge=0.0, le=1.0)
    assumed_downtime_months: float = Field(..., ge=0.0)


class SelfStorageFacilityMetrics(PointInTimeRecord):
    """High-velocity operational telemetry for Self-Storage funds."""

    property_master_id: str
    physical_occupancy: float = Field(..., ge=0.0, le=1.0)
    economic_occupancy: float = Field(..., ge=0.0, le=1.0)
    avg_in_place_rate_psf: float = Field(..., gt=0)
    avg_street_rate_psf: float = Field(..., gt=0)
    ecri_notices_sent: int = Field(default=0, ge=0)
    ecri_avg_increase_pct: float = Field(default=0.0)
    move_ins: int = Field(default=0, ge=0)
    move_outs: int = Field(default=0, ge=0)
    trade_area_3mi_sf_per_capita: Optional[float] = Field(default=None, gt=0)


class SeniorLivingFacilityMetrics(PointInTimeRecord):
    """Operational, acuity, labor, and CMS telemetry for Healthcare/Senior Living."""

    property_master_id: str
    operator_id: str
    operator_name: str = Field(default="Unknown Operator")
    census_occupancy: float = Field(..., ge=0.0, le=1.0)
    revpor_monthly: float = Field(..., gt=0, description="Revenue per occupied room/unit.")
    care_fee_capture_pct: float = Field(
        default=0.85, ge=0.0, le=1.0, description="Billed vs. assessed resident acuity capture."
    )
    ebitdar_margin: float = Field(..., ge=-1.0, le=1.0)
    ebitdar_coverage_ratio: Optional[float] = Field(default=None, ge=0.0)
    agency_labor_pct_of_payroll: float = Field(..., ge=0.0, le=1.0)
    rn_turnover_annualized: Optional[float] = Field(default=None, ge=0.0)
    local_rn_wage_yoy_pct: float = Field(default=0.04)
    cms_overall_star_rating: Optional[int] = Field(default=None, ge=1, le=5)
    cms_deficiency_count_12m: Optional[int] = Field(default=None, ge=0)


class VendorSubmarketSnapshot(PointInTimeRecord):
    """Submarket fundamentals panel blending CoStar, CompStak, BLS QCEW, and Census."""

    submarket_id: str
    cbsa_code: str
    metro_name: str
    submarket_name: str
    sector: PropertySector
    under_construction_pct: float = Field(..., ge=0.0)
    deliveries_pct_4q: float = Field(..., ge=0.0)
    permits_yoy_pct: float
    asking_rent_growth_yoy: float
    effective_rent_growth_yoy: float
    concession_months: float = Field(..., ge=0.0)
    vacancy_rate: float = Field(..., ge=0.0, le=1.0)
    market_cap_rate: float = Field(..., gt=0.0, lt=0.25)
    qcew_sector_job_growth_yoy: float
    senior_pop_75plus_cagr: float = Field(default=0.03)
    housing_mobility_index: float = Field(default=100.0)


class PublicPrivateBenchmarkPoint(PointInTimeRecord):
    """Quarterly NCREIF vs. Public REIT & Macro leading-indicator benchmark series."""

    sector: PropertySector
    ncreif_reported_return_qtr: float
    reit_implied_cap_rate: float = Field(..., gt=0.0, lt=0.25)
    reit_total_return_qtr: float
    reit_ssnoi_growth_yoy: float
    compstak_concession_index: float
    treasury_10y_pct: float
    cre_sloos_tightening_net_pct: float
    discount_to_replacement_cost_pct: float


class LeaseRecord(BaseModel):
    """Commercial tenant lease record powering Pillar 1 Model 1.3 (Rollover Survival)."""

    lease_id: str
    property_master_id: str
    tenant_parent_id: str
    tenant_name: str
    tenant_industry: str
    sqft: float = Field(..., gt=0)
    pct_of_property_revenue: float = Field(..., gt=0.0, le=1.0)
    in_place_rent_psf: float = Field(..., gt=0)
    compstak_market_effective_rent_psf: float = Field(..., gt=0)
    lease_expiry_date: date
    tenant_edf_bps: float = Field(..., ge=0.0, description="Moody's Expected Default Frequency.")
    building_obsolescence_score: float = Field(..., ge=0.0, le=100.0)
    is_subleased_or_dark: bool = False


class UnderwritingArchiveRecord(BaseModel):
    """Historical IC underwriting vs. realized actuals for Pillar 4 Bias Audit."""

    deal_id: str
    property_master_id: str
    fund_id: str
    sector: PropertySector
    vintage_year: int = Field(..., ge=2010, le=2030)
    deal_team: str
    entry_cap_rate_uw: float = Field(..., gt=0.0, lt=0.25)
    exit_cap_rate_uw: float = Field(..., gt=0.0, lt=0.25)
    exit_cap_rate_actual_or_mark: float = Field(..., gt=0.0, lt=0.25)
    yr2_rent_growth_uw: float
    yr2_rent_growth_actual: float
    yr2_opex_growth_uw: float
    yr2_opex_growth_actual: float
    market_rent_surprise_pct: float
    target_irr_uw: float
    realized_or_projected_irr: float
    capex_budget_usd: float = Field(..., ge=0.0)
    capex_actual_usd: float = Field(..., ge=0.0)


class StorageTenantCohort(PointInTimeRecord):
    """Unit-cohort panel powering Pillar 3 Model 3.1 (Self-Storage ECRI Elasticity)."""

    property_master_id: str
    cohort_id: str
    unit_size_band: str = Field(..., description="small_5x5 | medium_10x10 | large_10x20")
    is_climate_controlled: bool
    tenure_months: int = Field(..., ge=1)
    tenant_count: int = Field(..., ge=1)
    in_place_rate_monthly: float = Field(..., gt=0)
    street_rate_monthly: float = Field(..., gt=0)
    competitor_street_rate_monthly: float = Field(..., gt=0)
    trade_area_3mi_sf_per_capita: float = Field(..., gt=0)
    housing_mobility_score: float = Field(..., gt=0)
    last_ecri_pct: float = Field(default=0.08)
    observed_12m_moveout_rate: float = Field(..., ge=0.0, le=1.0)


class MacroSeriesPoint(PointInTimeRecord):
    """Canonical point-in-time public macro/local series observation."""

    source: str = Field(..., description="e.g., FRED, BLS_QCEW, CENSUS_BPS, ZILLOW, CMS.")
    series_id: str
    geography_code: str = Field(
        default="US", description="US, state FIPS, county FIPS, or 5-digit CBSA code."
    )
    value: float
    units: str


class ModelBacktestMetric(BaseModel):
    """Audit record documenting out-of-time walk-forward validation performance."""

    run_id: str
    model_id: str
    pillar: ModelPillar
    validation_method: str
    n_folds: int = Field(..., ge=1)
    embargo_periods: int = Field(..., ge=0)
    primary_metric_name: str
    primary_metric_value: float
    baseline_metric_value: float
    economic_lift_summary: str


class GoldPredictionSignal(BaseModel):
    """Single Gold-layer serving contract powering Power BI, Tableau, and HTML web apps.

    Every predictive model writes rows conforming to this schema so visual tools
    never re-implement statistical logic and always display uncertainty + actions.
    """

    run_id: str
    model_id: str
    pillar: ModelPillar
    entity_type: str = Field(..., description="property | submarket | operator | fund | loan | sector")
    entity_id: str
    entity_name: Optional[str] = None
    fund_id: Optional[str] = None
    sector: Optional[str] = None
    as_of_date: date
    horizon_quarters: int = Field(..., ge=0)
    metric_name: str
    point_estimate: float
    lower_bound_p10: Optional[float] = None
    upper_bound_p90: Optional[float] = None
    benchmark_value: Optional[float] = None
    alpha_or_gap: Optional[float] = None
    risk_tier: RiskTier
    primary_driver: str = Field(..., description="Plain-English real estate explanation.")
    recommended_action: str = Field(..., description="Concrete IC/AM intervention.")
    estimated_dollar_impact: Optional[float] = None
