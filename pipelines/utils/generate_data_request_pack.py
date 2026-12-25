"""Generates the formatted multi-tab IT & Data Onboarding Request Excel Workbook.

Outputs `outputs/templates/PERE_Data_Onboarding_Request_Pack.xlsx`—ready to hand
directly to IT, Snowflake DW, Fund Accounting (Yardi/MRI), Valuations (ARGUS),
Capital Markets (Chatham/Debt), Self-Storage Ops, and Senior Living JV Ops teams.

Usage:
    python3 pipelines/utils/generate_data_request_pack.py
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

REPO_ROOT = Path(__file__).resolve().parents[2]

HEADER_FILL = PatternFill("solid", fgColor="0F172A")
SUBHDR_FILL = PatternFill("solid", fgColor="1E3A8A")
SAMPLE_FILL = PatternFill("solid", fgColor="F1F5F9")
REQ_FILL = PatternFill("solid", fgColor="FEE2E2")
OPT_FILL = PatternFill("solid", fgColor="E0F2FE")
HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
TITLE_FONT = Font(name="Calibri", size=14, bold=True, color="0F172A")
BOLD_FONT = Font(name="Calibri", size=10, bold=True, color="0F172A")
BODY_FONT = Font(name="Calibri", size=10, color="1E293B")
THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)

TAB_SPECS: list[dict[str, Any]] = [
    {
        "tab": "01_PropertyMaster",
        "wave": "Wave 1A (Required Spine)",
        "owner": "Data Engineering / Yardi Admin",
        "desc": "Canonical 1-row-per-property crosswalk linking Yardi, ARGUS, Debt, CoStar, and CMS.",
        "columns": [
            ("property_master_id", "STRING", "REQUIRED", "Immutable firm property UUID (e.g. PROP-0001)", "PROP-0001", "PROP-0002", "PROP-0003"),
            ("property_name", "STRING", "REQUIRED", "Official asset name", "Dallas Logistics Hub #01", "Tampa Memory Care #04", "Austin Storage #12"),
            ("fund_id", "STRING", "REQUIRED", "Fund or vehicle identifier", "FUND-CORE-ODCE", "FUND-ALT-HEALTHCARE-II", "FUND-ALT-STORAGE-II"),
            ("fund_strategy", "ENUM", "REQUIRED", "core|core_plus|value_add|opportunistic|alt_self_storage|alt_healthcare_senior", "core", "alt_healthcare_senior", "alt_self_storage"),
            ("sector", "ENUM", "REQUIRED", "multifamily|industrial|office|retail|self_storage|senior_living_il|senior_living_al_mc|skilled_nursing|medical_office", "industrial", "senior_living_al_mc", "self_storage"),
            ("street_address", "STRING", "REQUIRED", "Street address for fuzzy/geo resolution", "1400 Commerce Pkwy", "2200 Bayshore Blvd", "890 Congress Ave"),
            ("cbsa_code", "STRING", "REQUIRED", "5-digit OMB CBSA/MSA code", "19100", "45300", "12420"),
            ("latitude", "FLOAT", "REQUIRED", "WGS84 Latitude", 32.7767, 27.9506, 30.2672),
            ("longitude", "FLOAT", "REQUIRED", "WGS84 Longitude", -96.7970, -82.4572, -97.7431),
            ("gav_usd", "FLOAT", "REQUIRED", "Latest Gross Asset Value ($)", 245000000, 92000000, 48500000),
            ("operator_id", "STRING", "OPTIONAL", "External JV partner / operating manager ID", "OP-02", "OP-10", "OP-07"),
            ("costar_property_id", "STRING", "OPTIONAL", "CoStar unique Property ID", "CS-104882", "CS-209114", "CS-318229"),
            ("cms_ccn", "STRING", "OPTIONAL", "CMS Certification Number (Healthcare/SNF)", "", "105482", ""),
        ],
    },
    {
        "tab": "02_Debt_Schedule",
        "wave": "Wave 1A (Fastest CIO Win)",
        "owner": "Capital Markets / Chatham Financial",
        "desc": "Loan-level capital stack feeding Model 1.1 (Monte Carlo Debt Maturity Wall & Refi Cliff Radar).",
        "columns": [
            ("loan_id", "STRING", "REQUIRED", "Unique loan identifier", "LOAN-0101", "LOAN-0204", "LOAN-0318"),
            ("property_master_id", "STRING", "REQUIRED", "Foreign key to 01_PropertyMaster", "PROP-0001", "PROP-0002", "PROP-0003"),
            ("fund_id", "STRING", "REQUIRED", "Fund identifier", "FUND-CORE-ODCE", "FUND-ALT-HEALTHCARE-II", "FUND-ALT-STORAGE-II"),
            ("lender_name", "STRING", "REQUIRED", "Lender or CMBS trust name", "LifeCo Debt", "MoneyCenter Bank", "CMBS Conduit"),
            ("principal_balance", "FLOAT", "REQUIRED", "Current unpaid principal balance ($)", 110000000, 52000000, 24000000),
            ("is_floating", "BOOL", "REQUIRED", "TRUE if floating rate (SOFR+spread), FALSE if fixed", False, True, False),
            ("coupon_or_spread_bps", "FLOAT", "REQUIRED", "Fixed coupon bps OR floating spread over SOFR bps", 485, 265, 515),
            ("sofr_cap_strike_bps", "FLOAT", "OPTIONAL", "Active SOFR interest-rate cap strike (bps)", "", 350, ""),
            ("sofr_cap_expiry_date", "DATE", "OPTIONAL", "YYYY-MM-DD rate cap expiration", "", "2027-06-30", ""),
            ("maturity_date", "DATE", "REQUIRED", "YYYY-MM-DD loan maturity date", "2028-09-30", "2027-12-31", "2029-06-30"),
            ("amortization_years", "INT", "OPTIONAL", "30 for amortizing; blank for Interest-Only (IO)", "", 30, ""),
            ("covenant_min_dscr", "FLOAT", "OPTIONAL", "Lender DSCR covenant (default 1.25)", 1.25, 1.25, 1.20),
            ("covenant_min_debt_yield", "FLOAT", "OPTIONAL", "Lender min debt yield decimal (default 0.085)", 0.085, 0.090, 0.085),
        ],
    },
    {
        "tab": "03_Yardi_Financials",
        "wave": "Wave 3 (Wave 1A needs T12 NOI)",
        "owner": "Fund Accounting / Yardi-MRI",
        "desc": "Quarterly property P&L actuals vs. budget (min 12-20 quarters) powering Models 1.1, 1.4, 2.2, 3.3.",
        "columns": [
            ("property_master_id", "STRING", "REQUIRED", "Foreign key to 01_PropertyMaster", "PROP-0001", "PROP-0002", "PROP-0003"),
            ("period_end_date", "DATE", "REQUIRED", "Quarter-end date (YYYY-MM-DD)", "2026-09-30", "2026-09-30", "2026-09-30"),
            ("available_date", "DATE", "REQUIRED", "Date books closed (point-in-time guard >= period_end)", "2026-10-25", "2026-10-28", "2026-10-20"),
            ("gross_potential_revenue", "FLOAT", "REQUIRED", "Quarterly GPR ($)", 5400000, 4950000, 1280000),
            ("concessions_and_vacancy", "FLOAT", "REQUIRED", "Quarterly vacancy + free rent concessions ($)", 280000, 410000, 95000),
            ("effective_gross_income", "FLOAT", "REQUIRED", "Quarterly EGI ($)", 5120000, 4540000, 1185000),
            ("opex_insurance", "FLOAT", "REQUIRED", "Quarterly property insurance expense ($)", 185000, 290000, 52000),
            ("opex_property_tax", "FLOAT", "REQUIRED", "Quarterly real estate taxes ($)", 510000, 340000, 115000),
            ("opex_payroll_and_agency", "FLOAT", "REQUIRED", "Quarterly site payroll + agency/contract labor ($)", 310000, 1780000, 130000),
            ("opex_other", "FLOAT", "REQUIRED", "Remaining utilities, R&M, G&A ($)", 495000, 620000, 148000),
            ("noi_actual", "FLOAT", "REQUIRED", "Realized quarterly NOI ($)", 3620000, 1510000, 740000),
            ("noi_budget", "FLOAT", "OPTIONAL", "Annual budget quarterly NOI ($)", 3580000, 1690000, 725000),
            ("capex_spent", "FLOAT", "OPTIONAL", "Quarterly CapEx / TI / renovation spend ($)", 190000, 225000, 45000),
            ("occupancy_rate", "FLOAT", "REQUIRED", "Quarter-end physical occupancy (0-1)", 0.955, 0.862, 0.918),
        ],
    },
    {
        "tab": "04_ARGUS_Valuations",
        "wave": "Wave 3",
        "owner": "Valuations Team / ARGUS Enterprise",
        "desc": "Quarterly ARGUS DCF assumptions & appraisals feeding Model 1.5 (Shadow NAV) & Model 4.1.",
        "columns": [
            ("property_master_id", "STRING", "REQUIRED", "Foreign key to 01_PropertyMaster", "PROP-0001", "PROP-0002", "PROP-0003"),
            ("period_end_date", "DATE", "REQUIRED", "Valuation quarter-end date", "2026-09-30", "2026-09-30", "2026-09-30"),
            ("available_date", "DATE", "REQUIRED", "Appraisal sign-off date (>= period_end)", "2026-11-04", "2026-11-04", "2026-11-04"),
            ("appraised_value", "FLOAT", "REQUIRED", "Third-party appraised value ($)", 245000000, 92000000, 48500000),
            ("going_in_cap_rate", "FLOAT", "REQUIRED", "Implied Year-1 cap rate (decimal)", 0.0565, 0.0680, 0.0575),
            ("exit_cap_rate", "FLOAT", "REQUIRED", "Terminal / exit cap rate in ARGUS (decimal)", 0.0600, 0.0715, 0.0610),
            ("discount_rate", "FLOAT", "REQUIRED", "Unlevered DCF discount rate (decimal)", 0.0775, 0.0890, 0.0785),
            ("assumed_market_rent_growth_yr1", "FLOAT", "REQUIRED", "ARGUS Year-1 market rent growth (decimal)", 0.035, 0.042, 0.038),
            ("assumed_opex_growth_yr1", "FLOAT", "REQUIRED", "ARGUS Year-1 OpEx inflation (decimal)", 0.030, 0.035, 0.030),
            ("assumed_renewal_prob", "FLOAT", "REQUIRED", "ARGUS lease renewal probability (0-1)", 0.70, 0.65, 0.75),
            ("assumed_downtime_months", "FLOAT", "REQUIRED", "ARGUS vacant downtime months", 6.0, 4.0, 2.0),
        ],
    },
    {
        "tab": "05_IC_Underwriting",
        "wave": "Wave 1B / Wave 3",
        "owner": "Acquisitions / Investment Committee",
        "desc": "Historical acquisition IC underwriting vs. actuals feeding Model 4.1 (IC Bias Audit & CFaR).",
        "columns": [
            ("deal_id", "STRING", "REQUIRED", "IC Deal memo identifier", "IC-2021-014", "IC-2022-039", "IC-2020-008"),
            ("property_master_id", "STRING", "REQUIRED", "Foreign key to 01_PropertyMaster", "PROP-0001", "PROP-0002", "PROP-0003"),
            ("fund_id", "STRING", "REQUIRED", "Acquiring fund", "FUND-CORE-ODCE", "FUND-ALT-HEALTHCARE-II", "FUND-ALT-STORAGE-II"),
            ("sector", "ENUM", "REQUIRED", "Property sector", "industrial", "senior_living_al_mc", "self_storage"),
            ("vintage_year", "INT", "REQUIRED", "Acquisition closing year", 2021, 2022, 2020),
            ("deal_team", "STRING", "REQUIRED", "Regional or vertical acquisitions team", "West Coast Logistics", "Alternatives Specialty", "Alternatives Specialty"),
            ("entry_cap_rate_uw", "FLOAT", "REQUIRED", "Underwritten going-in cap rate", 0.0465, 0.0640, 0.0525),
            ("exit_cap_rate_uw", "FLOAT", "REQUIRED", "Original IC underwritten exit cap rate", 0.0490, 0.0665, 0.0550),
            ("exit_cap_rate_actual_or_mark", "FLOAT", "REQUIRED", "Realized disposition or current mark cap rate", 0.0565, 0.0705, 0.0595),
            ("yr2_rent_growth_uw", "FLOAT", "REQUIRED", "Underwritten Year-2 rent growth", 0.045, 0.040, 0.042),
            ("yr2_rent_growth_actual", "FLOAT", "REQUIRED", "Actual Year-2 rent growth achieved", 0.052, 0.036, 0.048),
            ("yr2_opex_growth_uw", "FLOAT", "REQUIRED", "Underwritten Year-2 OpEx inflation", 0.028, 0.030, 0.028),
            ("yr2_opex_growth_actual", "FLOAT", "REQUIRED", "Actual Year-2 OpEx inflation", 0.049, 0.068, 0.044),
            ("target_irr_uw", "FLOAT", "REQUIRED", "Original IC target levered IRR", 0.115, 0.138, 0.128),
            ("realized_or_projected_irr", "FLOAT", "REQUIRED", "Realized or re-forecasted IRR", 0.098, 0.112, 0.134),
            ("capex_budget_usd", "FLOAT", "REQUIRED", "Underwritten CapEx budget ($)", 6500000, 4200000, 1800000),
            ("capex_actual_usd", "FLOAT", "REQUIRED", "Actual CapEx spent ($)", 7100000, 4650000, 1890000),
        ],
    },
    {
        "tab": "06_SelfStorage_ECRI",
        "wave": "Wave 1B (90-Day P&L Proof)",
        "owner": "Self-Storage Revenue Mgmt (SiteLink/Storable)",
        "desc": "Anonymized unit-cohort ECRI history (ZERO PII) feeding Model 3.1 & A/B Holdout Designer.",
        "columns": [
            ("property_master_id", "STRING", "REQUIRED", "Facility ID", "PROP-0003", "PROP-0003", "PROP-0003"),
            ("period_end_date", "DATE", "REQUIRED", "Quarter-end date", "2026-09-30", "2026-09-30", "2026-09-30"),
            ("available_date", "DATE", "REQUIRED", "Extract available date", "2026-10-10", "2026-10-10", "2026-10-10"),
            ("cohort_id", "STRING", "REQUIRED", "Anonymized cohort key", "SS-03-5x5-NC", "SS-03-10x10-CC", "SS-03-10x20-CC"),
            ("unit_size_band", "ENUM", "REQUIRED", "small_5x5 | medium_10x10 | large_10x20", "small_5x5", "medium_10x10", "large_10x20"),
            ("is_climate_controlled", "BOOL", "REQUIRED", "TRUE if climate-controlled", False, True, True),
            ("tenure_months", "INT", "REQUIRED", "Median tenant tenure in months", 6, 26, 36),
            ("tenant_count", "INT", "REQUIRED", "Occupied units in cohort", 115, 168, 74),
            ("in_place_rate_monthly", "FLOAT", "REQUIRED", "Avg current monthly in-place rent ($)", 94.0, 212.0, 328.0),
            ("street_rate_monthly", "FLOAT", "REQUIRED", "Current facility street asking rate ($)", 86.0, 195.0, 295.0),
            ("competitor_street_rate_monthly", "FLOAT", "REQUIRED", "3-mile Radius+/TractIQ comp street rate ($)", 89.0, 204.0, 310.0),
            ("trade_area_3mi_sf_per_capita", "FLOAT", "REQUIRED", "3-mile trade-area supply SF per capita", 7.4, 7.4, 7.4),
            ("last_ecri_pct", "FLOAT", "REQUIRED", "Historical ECRI % increase sent (decimal)", 0.08, 0.12, 0.14),
            ("observed_12m_moveout_rate", "FLOAT", "REQUIRED", "Observed 12M cohort move-out rate (0-1)", 0.42, 0.29, 0.24),
        ],
    },
    {
        "tab": "07_SeniorLiving_Ops",
        "wave": "Wave 1B / Wave 3",
        "owner": "Healthcare Asset Mgmt / JV Operators",
        "desc": "Facility-level operational, staffing & CMS metrics (ZERO HIPAA PHI) feeding Models 1.2 & 3.2.",
        "columns": [
            ("property_master_id", "STRING", "REQUIRED", "Facility ID", "PROP-0002", "PROP-0018", "PROP-0024"),
            ("operator_id", "STRING", "REQUIRED", "Operating partner ID", "OP-10", "OP-09", "OP-11"),
            ("operator_name", "STRING", "REQUIRED", "Operating partner name", "CareBridge Living", "SilverCrest Senior", "Beacon Health"),
            ("period_end_date", "DATE", "REQUIRED", "Quarter-end date", "2026-09-30", "2026-09-30", "2026-09-30"),
            ("available_date", "DATE", "REQUIRED", "Operator package close date", "2026-10-28", "2026-10-25", "2026-10-26"),
            ("census_occupancy", "FLOAT", "REQUIRED", "Average quarterly resident occupancy (0-1)", 0.815, 0.934, 0.892),
            ("revpor_monthly", "FLOAT", "REQUIRED", "Monthly revenue per occupied unit ($)", 6950, 7420, 6680),
            ("care_fee_capture_pct", "FLOAT", "OPTIONAL", "Billed vs. EHR assessed care-level capture (0-1)", 0.76, 0.94, 0.89),
            ("ebitdar_margin", "FLOAT", "REQUIRED", "Facility EBITDAR margin (decimal)", 0.215, 0.348, 0.295),
            ("ebitdar_coverage_ratio", "FLOAT", "REQUIRED", "EBITDAR / Rent or Debt Service coverage", 1.04, 1.62, 1.38),
            ("agency_labor_pct_of_payroll", "FLOAT", "REQUIRED", "Contract/agency nurse spend % of total payroll", 0.195, 0.038, 0.072),
            ("rn_turnover_annualized", "FLOAT", "OPTIONAL", "Annualized RN turnover rate (0-1)", 0.64, 0.29, 0.41),
            ("cms_overall_star_rating", "INT", "OPTIONAL", "CMS Care Compare overall rating (1-5)", 2, 5, 4),
            ("cms_deficiency_count_12m", "INT", "OPTIONAL", "CMS 12-month health deficiency citations", 11, 2, 4),
        ],
    },
    {
        "tab": "08_Vendor_Benchmarks",
        "wave": "Wave 2",
        "owner": "Research & Vendor Data Admin",
        "desc": "Standardized layouts for NCREIF NPI/ODCE, CoStar Submarkets, CompStak Leases & Moody's CMBS.",
        "columns": [
            ("vendor_source", "STRING", "REQUIRED", "NCREIF | COSTAR | COMPSTAK | MOODYS_CMBS", "NCREIF_NPI", "COSTAR_SUBMKT", "MOODYS_CMBS"),
            ("period_end_date", "DATE", "REQUIRED", "Quarter-end date", "2026-09-30", "2026-09-30", "2026-09-30"),
            ("available_date", "DATE", "REQUIRED", "Vendor publication release date", "2026-11-05", "2026-10-20", "2026-10-15"),
            ("geography_key", "STRING", "REQUIRED", "CBSA code, Division, or Submarket ID", "US / 19100", "SUB-DAL-IND-01", "19100"),
            ("sector", "ENUM", "REQUIRED", "Normalized property sector", "industrial", "industrial", "office"),
            ("primary_metric_1", "FLOAT", "REQUIRED", "NCREIF Total Return | CoStar UC % | CMBS Balance ($)", 0.0185, 0.041, 145000000),
            ("primary_metric_2", "FLOAT", "REQUIRED", "NCREIF Cap Rate | Effective Rent YoY | CMBS DSCR", 0.0525, 0.034, 1.02),
            ("primary_metric_3", "FLOAT", "OPTIONAL", "NCREIF NOI Growth | Concession Months | Special Servicing Flag", 0.041, 0.75, 1),
        ],
    },
]


def build_data_request_pack(output_path: Path | str | None = None) -> Path:
    """Create the professionally formatted Excel Data Onboarding Request Pack."""
    out = (
        Path(output_path)
        if output_path
        else (REPO_ROOT / "outputs" / "templates" / "PERE_Data_Onboarding_Request_Pack.xlsx")
    )
    out.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    ws0 = wb.active
    ws0.title = "00_Executive_Summary"
    ws0.views.sheetView[0].showGridLines = True

    ws0["A1"] = "Institutional PERE Predictive Analytics ($150B AUM) — IT & Data Onboarding Request Pack"
    ws0["A1"].font = TITLE_FONT
    ws0["A2"] = "Prepared for Data Engineering, Snowflake DW, Yardi/MRI, ARGUS Enterprise, Capital Markets, and Alt Fund Ops"
    ws0["A2"].font = Font(name="Calibri", size=10, italic=True, color="475569")

    summary_headers = ["Tab Name", "Rollout Wave", "Primary Owner", "Purpose & Models Unlocked", "Required Columns"]
    for col_i, h in enumerate(summary_headers, start=1):
        cell = ws0.cell(row=4, column=col_i, value=h)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.border = THIN_BORDER
        cell.alignment = Alignment(vertical="center")

    for r_i, spec in enumerate(TAB_SPECS, start=5):
        req_count = sum(1 for c in spec["columns"] if c[2] == "REQUIRED")
        vals = [spec["tab"], spec["wave"], spec["owner"], spec["desc"], f"{req_count} / {len(spec['columns'])} required"]
        for c_i, val in enumerate(vals, start=1):
            cell = ws0.cell(row=r_i, column=c_i, value=val)
            cell.font = BOLD_FONT if c_i == 1 else BODY_FONT
            cell.border = THIN_BORDER
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    ws0["A15"] = "CRITICAL DATA GOVERNANCE RULES (NON-NEGOTIABLE):"
    ws0["A15"].font = BOLD_FONT
    rules = [
        "1. Point-in-Time Discipline: Every historical extract must carry both period_end_date and available_date (>= period_end_date) to eliminate look-ahead leakage.",
        "2. Zero PII / Zero HIPAA PHI: Strip resident names, SSNs, medical records, and retail storage customer emails before export. Use cohort/facility grain.",
        "3. Canonical Property Spine: Populate 01_PropertyMaster once with Yardi/ARGUS/CoStar/CMS IDs + Lat/Lon; automated fuzzy matching handles residual gaps.",
        "4. Safe Delivery: Drop CSV/Parquet extracts into Snowflake STAGED views or encrypted local data/01_raw/ folders (gitignored by design).",
    ]
    for idx, rule in enumerate(rules, start=16):
        c = ws0.cell(row=idx, column=1, value=rule)
        c.font = BODY_FONT

    for col_idx, width in enumerate([24, 24, 32, 62, 18], start=1):
        ws0.column_dimensions[get_column_letter(col_idx)].width = width
    ws0.freeze_panes = "A5"

    # Build individual data-contract sheets
    for spec in TAB_SPECS:
        ws = wb.create_sheet(title=spec["tab"])
        ws["A1"] = f"{spec['tab']} — {spec['wave']} | Owner: {spec['owner']}"
        ws["A1"].font = TITLE_FONT
        ws["A2"] = spec["desc"]
        ws["A2"].font = Font(name="Calibri", size=10, italic=True, color="475569")

        headers = ["Column Name", "Data Type", "Requirement", "Institutional Definition & Validation Rule", "Example Row 1", "Example Row 2", "Example Row 3"]
        for c_i, h in enumerate(headers, start=1):
            cell = ws.cell(row=4, column=c_i, value=h)
            cell.fill = SUBHDR_FILL
            cell.font = HEADER_FONT
            cell.border = THIN_BORDER

        for r_i, col_def in enumerate(spec["columns"], start=5):
            for c_i, val in enumerate(col_def, start=1):
                cell = ws.cell(row=r_i, column=c_i, value=val)
                cell.border = THIN_BORDER
                cell.font = BOLD_FONT if c_i == 1 else BODY_FONT
                if c_i == 3:
                    cell.fill = REQ_FILL if val == "REQUIRED" else OPT_FILL
                    cell.alignment = Alignment(horizontal="center")
                elif c_i >= 5:
                    cell.fill = SAMPLE_FILL
                else:
                    cell.alignment = Alignment(wrap_text=True, vertical="top")

        for col_idx, width in enumerate([30, 12, 14, 52, 22, 22, 22], start=1):
            ws.column_dimensions[get_column_letter(col_idx)].width = width
        ws.freeze_panes = "A5"

    wb.save(out)
    print(f"[EXCEL] Generated formatted IT Data Onboarding Request Pack -> {out}")
    return out


if __name__ == "__main__":
    build_data_request_pack()
